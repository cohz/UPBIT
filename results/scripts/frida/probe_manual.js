// Decrypts single strings whose call arguments were computed by hand.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
function box(v) {
    if (Array.isArray(v)) return Java.array('int', v);
    if (v === 'int[]') return '[I';
    return v;
}
// [class, method, parameter types, arguments]
var JOBS = [
    ['j.x5We', 'a', ['int', 'byte', 'int', 'int', 'short'], [-113, 0, 737205131, -204337681, -51]],
    ['j.H3XD', 'a', ['int', 'int', 'char'], [13, 7, 42166]],
    ['j.kXeo', 'a', ['int', 'int[]'], [13, [-2120858248, -464289181, -1731658396, -1235395851, -1261006945, 792998969, -2095502741, -1691032097]]],
    ['j.kXeo', 'a', ['int', 'int[]'], [4, [-734317286, -625186096]]],
    ['j.kXeo', 'a', ['int', 'int[]'], [6, [-1585872838, -1953820890, 1174623916, 1158968843]]],
    ['j.kXeo', 'a', ['int', 'int[]'], [8, [-1585872838, -1953820890, 1174623916, 1158968843]]]
];
setTimeout(function () {
    Java.perform(function () {
        var Arrays = Java.use('java.util.Arrays');
        var loader = Java.classFactory.loader;
        for (var i = 0; i < JOBS.length; i++) {
            var job = JOBS[i];
            try {
                var Klass = Java.use(job[0]);
                Java.use('java.lang.Class').forName.overload('java.lang.String', 'boolean', 'java.lang.ClassLoader')
                    .call(Java.use('java.lang.Class'), job[0], true, loader);
                var types = job[2].map(box).concat(['[Ljava.lang.Object;']);
                var method = Klass[job[1]].overload.apply(Klass[job[1]], types);
                var out = Java.array('java.lang.Object', [null]);
                var args = job[3].map(function (v, k) { return job[2][k] === 'char' ? String.fromCharCode(v) : box(v); }).concat([out]);
                method.call.apply(method, [Klass].concat(args));
                send({ type: 'info', text: job[0] + '.' + job[1] + JSON.stringify(job[3]).slice(0, 40) + ' -> ' + String(Arrays.toString.overload('[Ljava.lang.Object;').call(Arrays, out)) });
            } catch (e) {
                send({ type: 'info', text: job[0] + '.' + job[1] + ' ERR ' + String(e).slice(0, 200) });
            }
        }
        send({ type: 'done' });
    });
}, 500);
