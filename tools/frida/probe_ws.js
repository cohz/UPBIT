// Builds a realtime command with the app's own classes and prints the JSON it sends.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
function show(label, fn) {
    try { send({ type: 'info', text: label + ': ' + fn() }); } catch (e) { send({ type: 'info', text: label + ' ERR ' + String(e).slice(0, 300) }); }
}
setTimeout(function () {
    Java.perform(function () {
        var X = Java.use('j.x5We');
        var CT = Java.use('com.dunamu.exchange.realtime.command.CommandType');
        var O = Java.use('j.OCBc');
        var D = Java.use('j.D1A0');
        var Arrays = Java.use('java.util.Arrays');
        var I = Java.use('j.x5We$S4y6');
        var loader = Java.classFactory.loader;
        [CT, X, O, D, I].forEach(function (K) {
            Java.use('java.lang.Class').forName.overload('java.lang.String', 'boolean', 'java.lang.ClassLoader')
                .call(Java.use('java.lang.Class'), String(K.class.getName()), true, loader);
        });
        show('ct', function () { return String(CT.CRIX_TRADE.value) + ' name=' + String(CT.CRIX_TRADE.value.name()); });
        show('ct values', function () { return String(Java.use('java.util.Arrays').toString(CT.values())); });
        show('iface', function () {
            var ms = I.class.getMethods(), out = [];
            for (var i = 0; i < ms.length; i++) out.push(String(ms[i].getName()));
            return out.join(',');
        });
        show('x5we ctors', function () {
            var cs = X.class.getDeclaredConstructors(), out = [];
            for (var i = 0; i < cs.length; i++) out.push(String(cs[i].toString()));
            return out.join(' || ');
        });
        var Provider = Java.registerClass({
            name: 'org.probe.WsProvider2',
            implements: [I],
            methods: {
                BaF4: function () { return Java.use('java.math.BigDecimal').ONE.value; },
                aj6e: function (s) { return s; }
            }
        });
        var provider = Provider.$new();
        show('provider', function () { return String(provider) + ' class=' + String(provider.getClass().getName()); });
        show('ctor', function () { var c = X.$new(CT.CRIX_TRADE.value, provider, 0); return String(c); });
        var cmd = X.$new(CT.CRIX_TRADE.value, provider, 0);
        cmd.S9sc(Arrays.asList(Java.array('java.lang.String', ['KRW-BTC'])));
        var o = O.$new();
        o.BaF4(cmd);
        show('OCBc.S4y6', function () { return String(o.S4y6()); });
        show('cmd.toString', function () { return String(cmd.toString()); });
        show('D1A0.aj6e', function () { return String(D.INSTANCE.value.aj6e()); });
        show('D1A0.S4y6', function () { return String(D.INSTANCE.value.S4y6()); });
        show('cmd.S4y6', function () { return String(cmd.S4y6()); });
        show('cmd.aj6e', function () { return String(cmd.aj6e()); });
        send({ type: 'done' });
    });
}, 500);
