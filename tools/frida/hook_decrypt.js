// Hooks every string decryptor of the encrypted classes and reports each string
// the app decrypts while the script is attached. Also records the URLs the
// app's OkHttp client builds and the members its obfuscation runtime resolved.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`
// and fills in __CLASSES__ with the names of the encrypted classes.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

var SEEN = {};
var CLASSES = __CLASSES__;

function hookDecryptor(cls) {
    var Klass = Java.use(cls);
    var methods = Klass.class.getDeclaredMethods();
    var hooked = 0;
    for (var i = 0; i < methods.length; i++) {
        var m = methods[i];
        var types = m.getParameterTypes();
        if (types.length !== 4) {
            continue;
        }
        if (String(types[0].getName()) !== 'int' || String(types[1].getName()) !== 'int'
                || String(types[2].getName()) !== 'char' || String(types[3].getName()) !== '[Ljava.lang.Object;') {
            continue;
        }
        var name = String(m.getName());
        var target = Klass[name].overload('int', 'int', 'char', '[Ljava.lang.Object;');
        (function (t, clsName) {
            t.implementation = function (off, len, key, out) {
                t.call(this, off, len, key, out);
                var id = clsName + ':' + off + ':' + len + ':' + key;
                if (!SEEN[id] && out[0] !== null) {
                    SEEN[id] = 1;
                    send({ type: 'dec', cls: clsName, off: off, len: len, key: key, text: String(out[0]) });
                }
            };
        })(target, cls);
        hooked++;
    }
    return hooked;
}

function hookDecryptors() {
    var ok = 0;
    var failed = 0;
    for (var i = 0; i < CLASSES.length; i++) {
        var cls = CLASSES[i];
        try {
            if (hookDecryptor(cls) > 0) {
                ok++;
            }
        } catch (e) {
            failed++;
        }
    }
    send({ type: 'info', text: 'decryptors hooked: ' + ok + ', failed: ' + failed });
}

function dumpRuntimeCache() {
    ['j.xKmt', 'j.xKmt_1', 'j.catQ'].forEach(function (name) {
        try {
            var Klass = Java.use(name);
            var fields = Klass.class.getDeclaredFields();
            for (var i = 0; i < fields.length; i++) {
                var f = fields[i];
                f.setAccessible(true);
                if (String(f.getType().getName()).indexOf('Map') < 0) {
                    continue;
                }
                var value = f.get(null);
                if (value === null) {
                    continue;
                }
                var entries = value.entrySet().iterator();
                while (entries.hasNext()) {
                    var e = entries.next();
                    send({ type: 'cache', owner: name, hash: String(e.getKey()), member: String(e.getValue()) });
                }
            }
        } catch (err) {
            send({ type: 'info', text: 'cache ' + name + ': ' + String(err) });
        }
    });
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
            if (typeName !== 'okhttp3.HttpUrl' && typeName !== 'java.lang.String')  {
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
        var HttpUrlBuilder = Java.use('okhttp3.HttpUrl$Builder');
        var methods2 = HttpUrlBuilder.class.getDeclaredMethods();
        for (var j = 0; j < methods2.length; j++) {
            var m3 = methods2[j];
            if (m3.getParameterTypes().length !== 0 || String(m3.getReturnType().getName()) !== 'okhttp3.HttpUrl') {
                continue;
            }
            var t3 = HttpUrlBuilder[String(m3.getName())].overload();
            (function (t) {
                t.implementation = function () {
                    var built = t.call(this);
                    send({ type: 'http', url: String(built) });
                    return built;
                };
            })(t3);
            count++;
        }
        send({ type: 'info', text: 'okhttp hooks: ' + count });
    } catch (e) {
        send({ type: 'error', where: 'hookOkHttp', text: String(e) });
    }
}

setTimeout(function () {
    Java.perform(function () {
        hookOkHttp();
        try {
            hookDecryptors();
        } catch (e) {
            send({ type: 'error', where: 'hookDecryptors', text: String(e) });
        }
        try {
            dumpRuntimeCache();
        } catch (e2) {
            send({ type: 'error', where: 'dumpRuntimeCache', text: String(e2) });
        }
        send({ type: 'info', text: 'ready' });
    });
}, 500);
