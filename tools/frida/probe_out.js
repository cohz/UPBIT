// Finds a working way to read the Object[1] out-array after a decryptor call.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
function chars(values) {
    var Character = Java.use('java.lang.Character');
    var ReflectArray = Java.use('java.lang.reflect.Array');
    var array = ReflectArray.newInstance.overload('java.lang.Class', 'int').call(ReflectArray, Character.TYPE.value, values.length);
    var setter = ReflectArray.setChar.overload('java.lang.Object', 'int', 'char');
    for (var i = 0; i < values.length; i++) setter.call(ReflectArray, array, i, String.fromCharCode(values[i]));
    return array;
}
function show(label, fn) {
    try { send({ type: 'info', text: label + ': ' + fn() }); } catch (e) { send({ type: 'info', text: label + ' ERR ' + String(e).slice(0, 300) }); }
}
setTimeout(function () {
    Java.perform(function () {
        var ReflectArray = Java.use('java.lang.reflect.Array');
        var Arrays = Java.use('java.util.Arrays');
        var Klass = Java.use('j.XeY1');
        var method = Klass.a.overload('[C', 'int', '[C', '[C', 'char', '[Ljava.lang.Object;');
        var out = Java.array('java.lang.Object', [null]);
        method.call(Klass, chars([11724, 17579, 59459, 14675]), 1128573741, chars([47141, 43687, 10993, 7833, 37971]), chars([0, 0, 0, 0]),
                    String.fromCharCode(21480), out);
        show('1 direct Array.get(out,0)', function () { return ReflectArray.get(out, 0); });
        show('2 overload call', function () { return ReflectArray.get.overload('java.lang.Object', 'int').call(ReflectArray, out, 0); });
        show('3 out[0]', function () { return out[0]; });
        show('4 Arrays.toString', function () { return Arrays.toString.overload('[Ljava.lang.Object;').call(Arrays, out); });
        show('5 Array.getLength', function () { return ReflectArray.getLength.overload('java.lang.Object').call(ReflectArray, out); });
        send({ type: 'done' });
    });
}, 500);
