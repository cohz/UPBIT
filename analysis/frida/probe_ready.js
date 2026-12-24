// Calls one class's string decryptor directly with chosen arguments and
// reports the result, to see how the key changes the output.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`
// and fills in {"cls": "com.dunamu.exchange.common.korea.network.urls.KrUrls", "off": 0, "len": 13, "keys": [35578, 0, 1, 2, 3, 4, 5, 100, 65535]} (see make_probe.py).
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
var PROBE = {"cls": "com.dunamu.exchange.common.korea.network.urls.KrUrls", "off": 0, "len": 13, "keys": [35578, 0, 1, 2, 3, 4, 5, 100, 65535]};   // {cls, off, len, keys:[...]}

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
            return { klass: Klass, name: String(methods[i].getName()) };
        }
    }
    return null;
}

function run() {
    var d = findDecryptor(PROBE.cls);
    if (d === null) {
        send({ type: 'error', text: 'no decryptor in ' + PROBE.cls });
        return;
    }
    var method = d.klass[d.name].overload('int', 'int', 'char', '[Ljava.lang.Object;');
    for (var i = 0; i < PROBE.keys.length; i++) {
        var key = PROBE.keys[i];
        try {
            var out = Java.array('java.lang.Object', [null]);
            method.call(d.klass, PROBE.off, PROBE.len, String.fromCharCode(key), out);
            send({ type: 'probe', key: key, text: out[0] === null ? null : String(out[0]) });
        } catch (e) {
            send({ type: 'probe', key: key, error: String(e) });
        }
    }
}

setTimeout(function () {
    Java.perform(function () {
        try {
            run();
        } catch (e) {
            send({ type: 'error', text: String(e) });
        }
    });
}, 800);
