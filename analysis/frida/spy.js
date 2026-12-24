// Watches the hidden mixing functions that every string decryptor calls through
// java.lang.reflect.Method.invoke, without hooking the decryptors themselves
// (the app's protection reacts to hooks on its own methods). Each decrypted
// character is recorded as (index, key, mixed value, result) so that the strings
// can be rebuilt and the cipher studied offline. Also records the URLs OkHttp
// builds and measures how fast the decryptor is.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`
// and fills in __CLASSES__ with the names of the encrypted classes.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

var CLASSES = __CLASSES__;
var C_ROWS = [];
var A_SEEN = {};
var A_ROWS = [];
var STATS = { c: 0, a: 0 };

function flush() {
    if (C_ROWS.length > 0) {
        send({ type: 'c', rows: C_ROWS });
        C_ROWS = [];
    }
    if (A_ROWS.length > 0) {
        send({ type: 'a', rows: A_ROWS });
        A_ROWS = [];
    }
}

function classNameOf(v) {
    return (v !== null && v !== undefined && typeof v === 'object') ? v.$className : '';
}

function hookInvoke() {
    var Method = Java.use('java.lang.reflect.Method');
    var inv = Method.invoke.overload('java.lang.Object', '[Ljava.lang.Object;');
    inv.implementation = function (obj, args) {
        var r = inv.call(this, obj, args);
        try {
            if (args !== null) {
                var n = args.length;
                if (n === 4) {
                    // c(mixed value, index, seed, key): result low 16 bits is the character.
                    if (classNameOf(args[3]) === 'java.lang.Integer' && classNameOf(args[1]) === 'java.lang.Long'
                            && classNameOf(args[2]) === 'java.lang.Long') {
                        STATS.c++;
                        C_ROWS.push(String(args[1]) + '\t' + String(args[3]) + '\t' + String(args[0]) + '\t'
                                + String(r) + '\t' + String(args[2]));
                    }
                } else if (n === 1) {
                    // a(cipher character) -> mixed value, one record per distinct input.
                    if (classNameOf(args[0]) === 'java.lang.Integer' && r !== null) {
                        STATS.a++;
                        var cs = String(args[0]);
                        if (A_SEEN[cs] === undefined) {
                            A_SEEN[cs] = 1;
                            A_ROWS.push(cs + '\t' + String(r));
                        }
                    }
                }
            }
        } catch (e) {
            // Keep the original result if the bookkeeping fails.
        }
        return r;
    };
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

function forceInit(cls) {
    var Class = Java.use('java.lang.Class');
    var loader = Java.classFactory.loader;
    if (loader === null) {
        loader = Java.use('java.lang.ClassLoader').getSystemClassLoader();
    }
    Class.forName.overload('java.lang.String', 'boolean', 'java.lang.ClassLoader').call(Class, cls, true, loader);
}

// OkHttp's method names are obfuscated in this build, so pick the hooks by
// signature: Request.Builder.url(HttpUrl or String) and HttpUrl.Builder.build().
function hookOkHttp() {
    try {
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
        send({ type: 'info', text: 'okhttp hooks: ' + count });
    } catch (e) {
        send({ type: 'error', where: 'hookOkHttp', text: String(e) });
    }
}

function timeDecryptor(cls) {
    var d = findDecryptor(cls);
    if (d === null) {
        send({ type: 'info', text: 'no decryptor in ' + cls });
        return;
    }
    var out = Java.array('java.lang.Object', [null]);
    d.method.call(d.klass, 0, 13, String.fromCharCode(35578), out);
    send({ type: 'sample', cls: cls, text: out[0] === null ? null : String(out[0]) });
    var t0 = Date.now();
    var rounds = 300;
    for (var i = 0; i < rounds; i++) {
        d.method.call(d.klass, 0, 13, String.fromCharCode(35578), out);
    }
    send({ type: 'info', text: 'decryptor: ' + ((Date.now() - t0) * 1000 / (rounds * 13)).toFixed(2) + ' us per char (13 chars per call)' });
    var t1 = Date.now();
    var out2 = Java.array('java.lang.Object', [null]);
    for (var j = 0; j < 10; j++) {
        d.method.call(d.klass, 0, 1000, String.fromCharCode(35578), out2);
    }
    send({ type: 'info', text: 'decryptor: ' + ((Date.now() - t1) * 1000 / 10000).toFixed(2) + ' us per char (1000 chars per call)' });
}

// The mixing functions live in a class that is not part of the APK's dex files;
// try to read the in-memory dex it was loaded from.
function dumpRuntimeDex() {
    var names = ['j.JZl9', 'j.xKmt'];
    for (var i = 0; i < names.length; i++) {
        try {
            var Klass = Java.use(names[i]);
            var clazz = Klass.class;
            var loader = clazz.getClassLoader();
            send({ type: 'info', text: names[i] + ' loader: ' + String(loader === null ? 'boot' : loader.$className
                    + ' ' + String(loader)) });
            var Class = Java.use('java.lang.Class');
            var getDex = Class.getDeclaredMethod('getDex', Java.array('java.lang.Class', []));
            getDex.setAccessible(true);
            var dex = getDex.invoke(clazz, Java.array('java.lang.Object', []));
            var Dex = Java.use('com.android.dex.Dex');
            var bytes = Java.cast(dex, Dex).getBytes();
            var n = bytes.length;
            send({ type: 'info', text: names[i] + ' dex bytes: ' + n });
            if (n > 0 && n <= 32 * 1024 * 1024) {
                var ab = new ArrayBuffer(n);
                var view = new Uint8Array(ab);
                for (var j = 0; j < n; j++) {
                    view[j] = bytes[j] & 255;
                }
                send({ type: 'dexbin', name: names[i], length: n }, ab);
            }
        } catch (e) {
            send({ type: 'info', text: 'dex ' + names[i] + ': ' + String(e).slice(0, 200) });
        }
    }
}

function start() {
    hookInvoke();
    hookOkHttp();
    var inited = 0;
    for (var i = 0; i < CLASSES.length; i++) {
        try {
            Java.use(CLASSES[i]);
            forceInit(CLASSES[i]);
            inited++;
        } catch (e) {
            // A class the app cannot load right now is skipped.
        }
    }
    send({ type: 'info', text: 'forced init: ' + inited });
    try {
        var KrUrls = Java.use('com.dunamu.exchange.common.korea.network.urls.KrUrls');
        KrUrls.$new();
    } catch (e) {
        send({ type: 'info', text: 'KrUrls: ' + String(e).slice(0, 200) });
    }
    flush();
    try {
        timeDecryptor('com.dunamu.exchange.common.korea.network.urls.KrUrls');
    } catch (e) {
        send({ type: 'info', text: 'timing: ' + String(e).slice(0, 200) });
    }
    flush();
    send({ type: 'info', text: 'ready: c=' + STATS.c + ' a=' + STATS.a });
    setInterval(flush, 4000);
    setTimeout(dumpRuntimeDex, 6000);
}

setTimeout(function () {
    Java.perform(function () {
        try {
            start();
        } catch (e) {
            send({ type: 'error', where: 'start', text: String(e) });
        }
    });
}, 1000);
