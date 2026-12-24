var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
setTimeout(function () {
    Java.perform(function () {
        try {
            var Klass = Java.use('com.google.android.material.behavior.SwipeDismissBehavior');
            var ms = Klass.class.getDeclaredMethods();
            send({ type: 'info', text: 'declared methods: ' + ms.length });
            for (var i = 0; i < ms.length; i++) {
                var ps = ms[i].getParameterTypes();
                var one = [];
                for (var j = 0; j < ps.length; j++) one.push(String(ps[j].getName()));
                send({ type: 'sig', name: String(ms[i].getName()), params: one.join(','), mod: String(ms[i].getModifiers()) });
            }
            var fs = Klass.class.getDeclaredFields();
            for (var k = 0; k < fs.length; k++) {
                send({ type: 'field', name: String(fs[k].getName()), type: String(fs[k].getType().getName()) });
            }
        } catch (e) {
            send({ type: 'info', text: 'error: ' + String(e) });
        }
        send({ type: 'info', text: 'done' });
    });
}, 1000);
