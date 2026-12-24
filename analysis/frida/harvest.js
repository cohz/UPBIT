// Forces every encrypted class to initialise and collects the decrypted strings
// the app keeps in its static cache fields (the decryptor stores each result in
// an Object[] owned by the call site). Strings decrypted later are caught by
// decryptor hooks, and the URLs OkHttp builds are recorded as well.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`
// and fills in __CLASSES__ with the names of the encrypted classes.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

var CLASSES = __CLASSES__;
var SEEN = {};
var STATS = { classes: 0, inited: 0, fields: 0, strings: 0 };

function isText(s) {
    if (typeof s !== 'string' || s.length < 2 || s.length > 40000) {
        return false;
    }
    var bad = 0;
    for (var i = 0; i < s.length; i++) {
        var c = s.charCodeAt(i);
        if ((c < 32 && c !== 9 && c !== 10 && c !== 13) || c === 65533 || c === 65535) {
            bad++;
        }
    }
    return bad * 20 <= s.length;
}

function fromCodes(arr) {
    var out = [];
    for (var i = 0; i < arr.length; i++) {
        var c = arr[i];
        if (typeof c !== 'number' || c < 0 || c > 65535) {
            return null;
        }
        out.push(String.fromCharCode(c));
    }
    return out.join('');
}

function walk(cls, where, v, depth, budget) {
    if (v === null || v === undefined || depth > 5 || budget.n <= 0) {
        return;
    }
    if (typeof v === 'string') {
        keep(cls, where, v);
        return;
    }
    if (typeof v === 'number' || typeof v === 'boolean') {
        return;
    }
    if (typeof v.length === 'number') {
        budget.n--;
        var asText = fromCodes(v);
        if (asText !== null && v.length > 1 && isText(asText) && v.length > 2) {
            keep(cls, where, asText);
            return;
        }
        for (var i = 0; i < v.length && budget.n > 0; i++) {
            walk(cls, where + '[' + i + ']', v[i], depth + 1, budget);
        }
        return;
    }
    if (typeof v.entrySet === 'function') {
        budget.n--;
        var it = v.entrySet().iterator();
        var n = 0;
        while (it.hasNext() && budget.n > 0 && n < 20000) {
            var e = it.next();
            walk(cls, where + '{' + n + '}', e.getValue(), depth + 1, budget);
            n++;
        }
        return;
    }
}

function keep(cls, where, s) {
    if (!isText(s)) {
        return;
    }
    var id = cls + '|' + where;
    if (SEEN[id]) {
        return;
    }
    SEEN[id] = 1;
    STATS.strings++;
    send({ type: 'str', cls: cls, where: where, text: s });
}

var CACHE_TYPES = ['[Ljava.lang.Object;', 'java.lang.String', '[Ljava.lang.String;', '[C'];

function harvestClass(cls) {
    var Klass = Java.use(cls);
    var fields = Klass.class.getDeclaredFields();
    var budget = { n: 40000 };
    var found = 0;
    for (var i = 0; i < fields.length; i++) {
        var f = fields[i];
        if ((f.getModifiers() & 8) === 0) {
            continue;
        }
        var tn = String(f.getType().getName());
        if (CACHE_TYPES.indexOf(tn) < 0 && tn.indexOf('Map') < 0) {
            continue;
        }
        found++;
        try {
            f.setAccessible(true);
            walk(cls, String(f.getName()), f.get(null), 0, budget);
        } catch (e) {
            send({ type: 'info', text: 'field ' + cls + '.' + f.getName() + ': ' + String(e).slice(0, 200) });
        }
    }
    return found;
}

function harvestAll(tag) {
    for (var i = 0; i < CLASSES.length; i++) {
        var cls = CLASSES[i];
        try {
            STATS.fields += harvestClass(cls);
        } catch (e) {
            // A class the app has not loaded yet is skipped silently.
        }
    }
    send({ type: 'info', text: 'harvest ' + tag + ': classes ' + STATS.classes + ', inited ' + STATS.inited
            + ', fields ' + STATS.fields + ', strings ' + STATS.strings });
}

function forceInit(cls) {
    var Class = Java.use('java.lang.Class');
    var loader = Java.classFactory.loader;
    if (loader === null) {
        loader = Java.use('java.lang.ClassLoader').getSystemClassLoader();
    }
    Class.forName.overload('java.lang.String', 'boolean', 'java.lang.ClassLoader').call(Class, cls, true, loader);
}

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
        try {
            if (hookDecryptor(CLASSES[i]) > 0) {
                ok++;
            }
        } catch (e) {
            failed++;
        }
    }
    send({ type: 'info', text: 'decryptors hooked: ' + ok + ', failed: ' + failed });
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

function start() {
    for (var i = 0; i < CLASSES.length; i++) {
        var cls = CLASSES[i];
        try {
            Java.use(cls);
            STATS.classes++;
        } catch (e) {
            continue;
        }
        try {
            forceInit(cls);
            STATS.inited++;
        } catch (e) {
            send({ type: 'info', text: 'init ' + cls + ': ' + String(e).slice(0, 160) });
        }
    }
    harvestAll('1');
    try {
        hookDecryptors();
    } catch (e) {
        send({ type: 'error', where: 'hookDecryptors', text: String(e) });
    }
    try {
        hookOkHttp();
    } catch (e) {
        send({ type: 'error', where: 'hookOkHttp2', text: String(e) });
    }
    send({ type: 'info', text: 'ready' });
    var round = 2;
    var timer = setInterval(function () {
        Java.perform(function () {
            try {
                harvestAll(String(round));
            } catch (e) {
                send({ type: 'error', where: 'harvest', text: String(e) });
            }
        });
        round++;
    }, 30000);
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
