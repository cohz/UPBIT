// Minimal-risk run: hooks only OkHttp (the configuration that already worked
// for the URL table), then calls the KrUrls decryptor directly to measure its
// speed, and tries to read the in-memory dex that holds the hidden mixing
// functions a(int) and c(long, long, long, int).
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

function log(text) {
    send({ type: 'info', text: text });
}

// OkHttp's method names are obfuscated in this build, so pick the hooks by
// signature: Request.Builder.url(HttpUrl or String).
function hookOkHttp() {
    var Builder = Java.use('okhttp3.Request$Builder');
    var methods = Builder.class.getDeclaredMethods();
    var count = 0;
    for (var i = 0; i < methods.length; i++) {
        var m = methods[i];
        var types = m.getParameterTypes();
        if (types.length !== 1 || String(m.getReturnType().getName()) !== 'okhttp3.Request$Builder') {
            continue;
        }
        var typeName = String(types[0].getName());
        if (typeName !== 'okhttp3.HttpUrl' && typeName !== 'java.lang.String') {
            continue;
        }
        var target = Builder[String(m.getName())].overload(typeName);
        (function (t) {
            t.implementation = function () {
                send({ type: 'http', url: String(arguments[0]) });
                return t.call(this, arguments[0]);
            };
        })(target);
        count++;
    }
    log('okhttp hooks: ' + count);
}

function findDecryptor(cls) {
    var Klass = Java.use(cls);
    var methods = Klass.class.getDeclaredMethods();
    for (var i = 0; i < methods.length; i++) {
        var types = methods[i].getParameterTypes();
        if (types.length !== 4) {
            continue;
        }
        if (String(types[0].getName()) === 'int' && String(types[1].getName()) === 'int'
                && String(types[2].getName()) === 'char' && String(types[3].getName()) === '[Ljava.lang.Object;') {
            return { klass: Klass, method: Klass[String(methods[i].getName())].overload('int', 'int', 'char', '[Ljava.lang.Object;') };
        }
    }
    return null;
}

function timeDecryptor() {
    var d = findDecryptor('com.dunamu.exchange.common.korea.network.urls.KrUrls');
    var out = Java.array('java.lang.Object', [null]);
    d.method.call(d.klass, 0, 13, String.fromCharCode(35578), out);
    send({ type: 'sample', text: out[0] === null ? null : String(out[0]) });
    var t0 = Date.now();
    for (var i = 0; i < 300; i++) {
        d.method.call(d.klass, 0, 13, String.fromCharCode(35578), out);
    }
    log('decryptor: ' + ((Date.now() - t0) * 1000 / (300 * 13)).toFixed(2) + ' us per char (13 chars per call)');
    var out2 = Java.array('java.lang.Object', [null]);
    d.method.call(d.klass, 0, 1000, String.fromCharCode(35578), out2);
    var t1 = Date.now();
    for (var j = 0; j < 10; j++) {
        d.method.call(d.klass, 0, 1000, String.fromCharCode(35578), out2);
    }
    log('decryptor: ' + ((Date.now() - t1) * 1000 / 10000).toFixed(2) + ' us per char (1000 chars per call)');
}

function listJZ(name) {
    try {
        var Klass = Java.use(name);
        var loader = Klass.class.getClassLoader();
        log(name + ' loader: ' + (loader === null ? 'boot' : loader.$className));
        var methods = Klass.class.getDeclaredMethods();
        var lines = [];
        for (var i = 0; i < methods.length; i++) {
            var types = methods[i].getParameterTypes();
            var sig = String(methods[i].getName()) + '(';
            for (var j = 0; j < types.length; j++) {
                sig += types[j].getName() + ',';
            }
            sig += ')' + methods[i].getReturnType().getName();
            lines.push(sig);
        }
        lines.sort();
        send({ type: 'jzmethods', name: name, sigs: lines });
        return true;
    } catch (e) {
        log('list ' + name + ': ' + String(e).slice(0, 160));
    }
    return false;
}

function sendDex(name, dex) {
    var Dex = Java.use('com.android.dex.Dex');
    var bytes = Java.cast(dex, Dex).getBytes();
    var n = bytes.length;
    log(name + ' dex bytes: ' + n);
    if (n <= 0 || n > 64 * 1024 * 1024) {
        return;
    }
    var ab = new ArrayBuffer(n);
    var view = new Uint8Array(ab);
    for (var i = 0; i < n; i++) {
        view[i] = bytes[i] & 255;
    }
    send({ type: 'dexbin', name: name, length: n }, ab);
}

// Class.getDex() is a hidden API on this Android version; it is on the
// greylist, so plain reflection is enough to reach it.
function dumpDex(name, seen) {
    try {
        var Klass = Java.use(name);
        var Class = Java.use('java.lang.Class');
        var getDex = Class.getDeclaredMethod('getDex', Java.array('java.lang.Class', []));
        getDex.setAccessible(true);
        var dex = getDex.invoke(Klass.class, Java.array('java.lang.Object', []));
        var id = String(Java.use('java.lang.System').identityHashCode(dex));
        if (seen[id] === 1) {
            log(name + ': same dex as an earlier class');
            return;
        }
        seen[id] = 1;
        sendDex(name, dex);
    } catch (e) {
        log('dex ' + name + ': ' + String(e).slice(0, 200));
    }
}

setTimeout(function () {
    Java.perform(function () {
        try {
            hookOkHttp();
        } catch (e) {
            log('hookOkHttp: ' + String(e).slice(0, 200));
        }
        try {
            timeDecryptor();
        } catch (e) {
            log('timeDecryptor: ' + String(e).slice(0, 200));
        }
        var seen = {};
        var names = ['j.JZl9', 'j.xKmt', 'j.catQ'];
        for (var i = 0; i < names.length; i++) {
            if (listJZ(names[i])) {
                dumpDex(names[i], seen);
            }
        }
        log('done');
    });
}, 1000);
