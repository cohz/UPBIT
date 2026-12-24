// Samples the hidden mixing functions a(int) and c(long, long, long, int)
// that the string decryptors use, so that the cipher can be rebuilt offline:
//   plain[k] = (char) c(a(cipher[k]), k, seed, key)
// a() is tabulated for every 16-bit input; c() is probed around the first
// call site of KrUrls, whose key (35578) and plaintext ("api.upbit.com") are
// known. Hooks only OkHttp, the configuration that already worked once.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

var INV, AINT, ALONG, AM, CM;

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

function boxInt(v) {
    return AINT.valueOf.overload('int').call(AINT, v);
}

function boxLong(v) {
    return ALONG.valueOf.overload('long').call(ALONG, v);
}

function aOf(t) {
    return String(INV.call(AM, null, Java.array('java.lang.Object', [boxInt(t)])));
}

function cOf(x, k, seed, key) {
    // x and seed are exact 64-bit values given as decimal strings.
    return String(INV.call(CM, null, Java.array('java.lang.Object', [
        boxLong(int64(x)), boxLong(int64(k)), boxLong(int64(seed)), boxInt(key)])));
}

function sample() {
    var t0 = Date.now();
    // Calls through Frida cost about a millisecond each, so a() is sampled
    // densely at the low end and thinly elsewhere instead of tabulated.
    var rows = [];
    function arow(t) {
        rows.push(t + '\t' + aOf(t));
    }
    for (var lo = 0; lo < 1024; lo++) {
        arow(lo);
    }
    for (var t = 1024; t < 65536; t += 61) {
        arow(t);
    }
    send({ type: 'atable', rows: rows });
    log('a samples: ' + rows.length + ' values in ' + (Date.now() - t0) + ' ms');

    var seed = '3442968067176279293';
    var key = 35578;
    // Cipher characters at the start of the KrUrls table (from the decompiled
    // class), for the first 40 positions.
    var cipher = 'A79B,A664,A47E,A22B,A071,AE73,AC60,AA68,A874,B621,B46D,B262,B061'.split(',');
    var out = [];
    function row(tag, x, k, kk, s) {
        out.push(tag + '\t' + x + '\t' + k + '\t' + String(kk) + '\t' + String(s) + '\t' + cOf(x, k, String(s), kk));
    }
    var x0 = aOf(parseInt(cipher[0], 16));
    for (var i = 0; i < cipher.length; i++) {
        row('site', aOf(parseInt(cipher[i], 16)), i, key, seed);
    }
    for (var k = 0; k < 64; k++) {
        row('ksweep', x0, k, key, seed);
    }
    for (var k2 = 0; k2 < 16; k2++) {
        row('kpow', x0, Math.pow(2, k2), key, seed);
    }
    var xv = int64(x0);
    row('x-1', String(xv.sub(1)), 0, key, seed);
    row('x+1', String(xv.add(1)), 0, key, seed);
    row('x^1', String(xv.xor(1)), 0, key, seed);
    row('x^2', String(xv.xor(2)), 0, key, seed);
    row('x^100', String(xv.xor(256)), 0, key, seed);
    row('x<<8', String(xv.shl(8)), 0, key, seed);
    row('x>>8', String(xv.shr(8)), 0, key, seed);
    row('x*2', String(xv.mul(2)), 0, key, seed);
    row('x=0', '0', 0, key, seed);
    row('x=1', '1', 0, key, seed);
    row('x=2', '2', 0, key, seed);
    row('x=2^40', String(int64(1).shl(40)), 0, key, seed);
    for (var d = -2; d <= 2; d++) {
        row('key+d', x0, 0, key + d, seed);
    }
    row('key^1', x0, 0, key ^ 1, seed);
    row('key^2', x0, 0, key ^ 2, seed);
    row('key^100', x0, 0, key ^ 256, seed);
    row('key^8000', x0, 0, key ^ 32768, seed);
    row('key=0', x0, 0, 0, seed);
    row('key=FFFF', x0, 0, 65535, seed);
    row('key=-1', x0, 0, -1, seed);
    var sv = int64(seed);
    row('seed+1', x0, 0, key, String(sv.add(1)));
    row('seed-1', x0, 0, key, String(sv.sub(1)));
    row('seed^1', x0, 0, key, String(sv.xor(1)));
    row('seed=0', x0, 0, key, '0');
    row('seed=1', x0, 0, key, '1');
    send({ type: 'csamples', rows: out });
    log('c samples: ' + out.length);
}

setTimeout(function () {
    Java.perform(function () {
        try {
            hookOkHttp();
        } catch (e) {
            log('hookOkHttp: ' + String(e).slice(0, 200));
        }
        try {
            var Method = Java.use('java.lang.reflect.Method');
            INV = Method.invoke.overload('java.lang.Object', '[Ljava.lang.Object;');
            AINT = Java.use('java.lang.Integer');
            ALONG = Java.use('java.lang.Long');
            AM = Java.cast(resolve('a', [AINT.TYPE.value], -1588567292), Method);
            CM = Java.cast(resolve('c', [ALONG.TYPE.value, ALONG.TYPE.value, ALONG.TYPE.value, AINT.TYPE.value], 1645332859), Method);
            log('a: ' + String(AM.getDeclaringClass().getName()) + ' c: ' + String(CM.getDeclaringClass().getName()));
            sample();
        } catch (e) {
            log('sample: ' + String(e).slice(0, 200));
        }
        log('done');
    });
}, 1000);
