// Opens the realtime websocket with the app's own OkHttp stack and the app's own command
// object, and reports what comes back (to tell server-side gating from client differences).
// The socket is cancelled before 'done' so that no callback runs after the script is gone.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
function note(text) { send({ type: 'info', text: String(text).substring(0, 1500) }); }
var HOST = 'wss://crix-ws-first.upbit.com/websocket';
var TYPES = ['CRIX_TRADE', 'RECENT_CRIX'];
function hex(bs, n) {
    var out = '';
    for (var i = 0; i < Math.min(n, 200); i++) out += ('0' + (bs.BQNA(i) & 255).toString(16)).slice(-2) + ' ';
    return out;
}
setTimeout(function () {
    Java.perform(function () {
        var count = 0, opened = 0;
        try {
            var loader = Java.classFactory.loader;
            ['j.OCBc', 'j.x5We', 'com.dunamu.exchange.realtime.command.CommandType', 'okhttp3.OkHttpClient', 'okhttp3.OkHttpClient$Builder',
             'okhttp3.Request$Builder', 'okhttp3.WebSocketListener', 'okio.ByteString'].forEach(function (n) {
                try {
                    Java.use('java.lang.Class').forName.overload('java.lang.String', 'boolean', 'java.lang.ClassLoader')
                        .call(Java.use('java.lang.Class'), n, true, loader);
                } catch (e) { note('init ' + n + ': ' + String(e).slice(0, 120)); }
            });
            note('classes ready');
            var CT = Java.use('com.dunamu.exchange.realtime.command.CommandType');
            var X = Java.use('j.x5We');
            var O = Java.use('j.OCBc');
            var Arrays = Java.use('java.util.Arrays');
            var I = Java.use('j.x5We$S4y6');
            var Provider = Java.registerClass({
                name: 'org.probe.WsProvider4',
                implements: [I],
                methods: { BaF4: function () { return Java.use('java.math.BigDecimal').ONE.value; }, aj6e: function (s) { return s; } }
            });
            var bodies = [];
            TYPES.forEach(function (t) {
                var cmd = X.$new(CT[t].value, Provider.$new(), 0);
                cmd.S9sc(Arrays.asList(Java.array('java.lang.String', ['KRW-BTC'])));
                var o = O.$new();
                o.BaF4(cmd);
                bodies.push(String(o.S4y6()));
            });
            note('bodies: ' + bodies.join('  ||  '));
            var Listener = Java.registerClass({
                name: 'org.probe.OkWsListener2',
                implements: [Java.use('okhttp3.WebSocketListener')],
                methods: {
                    BQNA: [{ returnType: 'void', argumentTypes: ['okhttp3.WebSocket', 'okhttp3.Response'], implementation: function (ws, resp) {
                        opened++;
                        note('open, code ' + resp.BQNA() + ', protocol ' + resp.YeIT());
                        for (var i = 0; i < bodies.length; i++) ws.BaF4(bodies[i]);
                        setTimeout(function () { try { ws.S4y6(); } catch (e) { note('cancel: ' + e); } }, 9000);
                    } }],
                    S4y6: [{ returnType: 'void', argumentTypes: ['okhttp3.WebSocket', 'java.lang.String'], implementation: function (ws, s) {
                        note('text: ' + String(s).substring(0, 300));
                    } }],
                    BaF4: [{ returnType: 'void', argumentTypes: ['okhttp3.WebSocket', 'int', 'java.lang.String'], implementation: function (ws, code, reason) {
                        note('closed ' + code + ' ' + reason);
                    } }],
                    S9sc: [
                        { returnType: 'void', argumentTypes: ['okhttp3.WebSocket', 'int', 'java.lang.String'], implementation: function (ws, code, reason) {
                            note('closing ' + code + ' ' + reason);
                        } },
                        { returnType: 'void', argumentTypes: ['okhttp3.WebSocket', 'java.lang.Throwable', 'okhttp3.Response'], implementation: function (ws, t, resp) {
                            note('failure: ' + String(t).substring(0, 160) + '; binary messages total ' + count);
                            setTimeout(function () { send({ type: 'done' }); }, 1500);
                        } },
                        { returnType: 'void', argumentTypes: ['okhttp3.WebSocket', 'okio.ByteString'], implementation: function (ws, bs) {
                            count++;
                            if (count <= 4) note('binary #' + count + ' ' + bs.Y3sL() + ' bytes: ' + hex(bs, bs.Y3sL()));
                        } },
                    ],
                }
            });
            note('listener registered');
            var Builder = Java.use('okhttp3.OkHttpClient$Builder');
            var ReqBuilder = Java.use('okhttp3.Request$Builder');
            var client = Builder.$new().BaF4();
            var request = ReqBuilder.$new().S4y6(HOST).S4y6();
            note('request ' + request);
            client.aj6e(request, Listener.$new());
            note('started');
        } catch (e) {
            note('ERR ' + String(e).slice(0, 300));
            send({ type: 'done' });
        }
    });
}, 500);
