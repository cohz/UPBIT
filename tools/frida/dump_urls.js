// Dumps the app's decrypted URL table and records every URL the app's OkHttp
// client builds while the script is attached.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

var STEP = 'start';

function dumpUrlTable(attempt) {
    Java.perform(function () {
        try {
            STEP = 'use KrUrls';
            var KrUrls = Java.use('com.dunamu.exchange.common.korea.network.urls.KrUrls');
            STEP = 'new KrUrls';
            var table = KrUrls.$new();
            STEP = 'superclass';
            var sup = table.getClass().getSuperclass();
            STEP = 'declared fields';
            var fields = sup.getDeclaredFields();
            for (var i = 0; i < fields.length; i++) {
                var f = fields[i];
                f.setAccessible(true);
                STEP = 'get field ' + i;
                var value = f.get(table);
                if (value === null) {
                    continue;
                }
                STEP = 'to string ' + i;
                send({ type: 'urls_raw', text: String(value) });
            }
            send({ type: 'info', text: 'dump finished' });
        } catch (e) {
            send({ type: 'error', where: 'dumpUrlTable', attempt: attempt, step: STEP, error: String(e) });
            if (attempt < 8) {
                setTimeout(function () { dumpUrlTable(attempt + 1); }, 4000);
            }
        }
    });
}

// OkHttp's method names are obfuscated in this build, so pick the hooks by
// signature: Request.Builder.url(HttpUrl) and HttpUrl.Builder.build().
function hookOkHttp() {
    Java.perform(function () {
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
                var method = Builder[String(m.getName())].overload(typeName);
                (function (target) {
                    target.implementation = function () {
                        send({ type: 'http', url: String(arguments[0]) });
                        return target.call(this, arguments[0]);
                    };
                })(method);
                count++;
            }
            send({ type: 'info', text: 'request builder hooks: ' + count });
        } catch (e) {
            send({ type: 'error', where: 'hookOkHttp', error: String(e) });
        }
        try {
            var HttpUrlBuilder = Java.use('okhttp3.HttpUrl$Builder');
            var methods2 = HttpUrlBuilder.class.getDeclaredMethods();
            var count2 = 0;
            for (var j = 0; j < methods2.length; j++) {
                var m3 = methods2[j];
                if (m3.getParameterTypes().length !== 0 || String(m3.getReturnType().getName()) !== 'okhttp3.HttpUrl') {
                    continue;
                }
                var target = HttpUrlBuilder[String(m3.getName())].overload();
                (function (t) {
                    t.implementation = function () {
                        var built = t.call(this);
                        send({ type: 'http', url: String(built) });
                        return built;
                    };
                })(target);
                count2++;
            }
            send({ type: 'info', text: 'httpurl builder hooks: ' + count2 });
        } catch (e2) {
            send({ type: 'error', where: 'hookHttpUrl', error: String(e2) });
        }
    });
}

setImmediate(function () {
    hookOkHttp();
    setTimeout(function () { dumpUrlTable(1); }, 5000);
});
