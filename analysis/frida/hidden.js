// Finds the hidden mixing functions through the app's own reflection cache and
// samples them, so that the string cipher can be rebuilt offline. Hooks only
// OkHttp (the configuration that already worked for the URL table) and reads
// the decryptor result through java.lang.reflect.Array, because Frida keeps a
// stale copy of Java arrays.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

var INV, AINT, ALONG;
var KR = 'com.dunamu.exchange.common.korea.network.urls.KrUrls';

function log(text) {
    send({ type: 'info', text: String(text) });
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

function initHelpers() {
    var Method = Java.use('java.lang.reflect.Method');
    INV = Method.invoke.overload('java.lang.Object', '[Ljava.lang.Object;');
    AINT = Java.use('java.lang.Integer');
    ALONG = Java.use('java.lang.Long');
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

// The decryptor resolves a and c through the obfuscation runtime; the hash is
// the runtime's cache key and the two leading values are the constants the
// decryptor passes for that member (see KrUrls.a).
function resolve(name, params, cacheHash) {
    var X = Java.use('j.xKmt');
    var cached = X.S9sc.overload('int').call(X, cacheHash);
    if (cached !== null) {
        return cached;
    }
    return X.aj6e.overload('int', 'int', 'char', 'int', 'boolean', 'java.lang.String', '[Ljava.lang.Class;')
            .call(X, name === 'a' ? 1460 : 54, name === 'a' ? 12 : 6, String.fromCharCode(0),
                    name === 'a' ? -2009411190 : 1266383861, false, name, Java.array('java.lang.Class', params));
}

function callStatic(m, args) {
    return INV.call(m, null, args);
}

function boxInt(v) {
    return AINT.valueOf.overload('int').call(AINT, v);
}

function describe(clazz) {
    var methods = clazz.getDeclaredMethods();
    var out = [];
    for (var i = 0; i < methods.length; i++) {
        var types = methods[i].getParameterTypes();
        var sig = String(methods[i].getName()) + '(';
        for (var j = 0; j < types.length; j++) {
            sig += String(types[j].getName()) + ',';
        }
        out.push(sig + ')' + String(methods[i].getReturnType().getName()));
    }
    out.sort();
    return out;
}

// Class.getDex() is a hidden API on this Android version; it is on the
// greylist, so plain reflection is enough to reach it.
function dumpDex(clazz, tag) {
    try {
        var Class = Java.use('java.lang.Class');
        var getDex = Class.getDeclaredMethod.overload('java.lang.String', '[Ljava.lang.Class;')
                .call(Class.class, 'getDex', Java.array('java.lang.Class', []));
        getDex.setAccessible(true);
        var dex = getDex.invoke.overload('java.lang.Object', '[Ljava.lang.Object;')
                .call(getDex, clazz, Java.array('java.lang.Object', []));
        var Dex = Java.use('com.android.dex.Dex');
        var bytes = Dex.getBytes.overload().call(dex, []);
        var n = bytes.length;
        log(tag + ' dex bytes: ' + n);
        if (n > 0 && n <= 64 * 1024 * 1024) {
            var ab = new ArrayBuffer(n);
            var view = new Uint8Array(ab);
            for (var i = 0; i < n; i++) {
                view[i] = bytes[i] & 255;
            }
            send({ type: 'dexbin', name: tag, length: n }, ab);
        }
    } catch (e) {
        log('dex ' + tag + ': ' + String(e).slice(0, 200));
    }
}

function sample(aM, cM) {
    var rows = [];
    for (var c = 0; c < 256; c++) {
        rows.push(c + '\t' + String(callStatic(aM, Java.array('java.lang.Object', [boxInt(c)]))));
    }
    send({ type: 'atable', rows: rows });

    var seed = int64('3442968067176279293');
    var key = 35578;
    var inputs = [0xA7, 0x9B, 0xA6, 0x64, 0x00, 0x01, 0xFF];
    var out = [];
    function ccall(x, k, s, kk) {
        return String(callStatic(cM, Java.array('java.lang.Object', [x, int64(k), s, boxInt(kk)])));
    }
    for (var i = 0; i < inputs.length; i++) {
        var x = callStatic(aM, Java.array('java.lang.Object', [boxInt(inputs[i])]));
        var xv = int64(String(x));
        for (var k = 0; k < 3; k++) {
            out.push(inputs[i] + '\t' + k + '\t' + ccall(x, k, seed, key));
        }
        // Variations that show how c reacts to each of its inputs.
        out.push('x+1\t' + inputs[i] + '\t' + ccall(int64(String(x)).add(1), 0, seed, key));
        out.push('x^1\t' + inputs[i] + '\t' + ccall(int64(String(x)).xor(1), 0, seed, key));
        out.push('x<<8\t' + inputs[i] + '\t' + ccall(int64(String(x)).shl(8), 0, seed, key));
        out.push('k=1\t' + inputs[i] + '\t' + ccall(x, 1, seed, key));
        out.push('k=256\t' + inputs[i] + '\t' + ccall(x, 256, seed, key));
        out.push('key+1\t' + inputs[i] + '\t' + ccall(x, 0, seed, key + 1));
        out.push('key^1\t' + inputs[i] + '\t' + ccall(x, 0, seed, key ^ 1));
        out.push('seed+1\t' + inputs[i] + '\t' + ccall(x, 0, int64(String(seed)).add(1), key));
        out.push('seed^1\t' + inputs[i] + '\t' + ccall(x, 0, int64(String(seed)).xor(1), key));
    }
    send({ type: 'csamples', rows: out });
}

setTimeout(function () {
    Java.perform(function () {
        try {
            initHelpers();
        } catch (e) {
            log('init: ' + String(e).slice(0, 200));
            return;
        }
        try {
            hookOkHttp();
        } catch (e) {
            log('hookOkHttp: ' + String(e).slice(0, 200));
        }
        try {
            var d = findDecryptor(KR);
            var out = Java.array('java.lang.Object', [null]);
            d.method.call(d.klass, 0, 13, String.fromCharCode(35578), out);
            var ReflectArray = Java.use('java.lang.reflect.Array');
            var value = ReflectArray.get.overload('java.lang.Object', 'int').call(ReflectArray, out, 0);
            send({ type: 'sample', text: value === null ? null : String(value) });
        } catch (e) {
            log('sample: ' + String(e).slice(0, 200));
        }
        try {
            var aObj = resolve('a', [AINT.TYPE.value], -1588567292);
            var cObj = resolve('c', [ALONG.TYPE.value, ALONG.TYPE.value, ALONG.TYPE.value, AINT.TYPE.value], 1645332859);
            var Method = Java.use('java.lang.reflect.Method');
            var aM = Java.cast(aObj, Method);
            var cM = Java.cast(cObj, Method);
            var hidden = cM.getDeclaringClass();
            log('hidden class: ' + String(hidden.getName()));
            send({ type: 'hidden_methods', sigs: describe(hidden) });
            dumpDex(hidden, 'hidden');
            sample(aM, cM);
        } catch (e) {
            log('hidden: ' + String(e).slice(0, 200));
        }
        log('done');
    });
}, 1000);
