// Debugs one decryptor call (PubInfo URL builder) with char arrays built by
// reflection and reports exactly what comes back.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

function chars(values) {
    var Character = Java.use('java.lang.Character');
    var ReflectArray = Java.use('java.lang.reflect.Array');
    var array = ReflectArray.newInstance.overload('java.lang.Class', 'int').call(ReflectArray, Character.TYPE.value, values.length);
    var setter = ReflectArray.setChar.overload('java.lang.Object', 'int', 'char');
    for (var i = 0; i < values.length; i++) {
        setter.call(ReflectArray, array, i, String.fromCharCode(values[i]));
    }
    return array;
}

function attempt(label, zerosKind) {
    try {
        var JString = Java.use('java.lang.String');
        var Arrays = Java.use('java.util.Arrays');
        var ReflectArray = Java.use('java.lang.reflect.Array');
        var Klass = Java.use('j.XeY1');
        var method = Klass.a.overload('[C', 'int', '[C', '[C', 'char', '[Ljava.lang.Object;');
        var out = Java.array('java.lang.Object', [null]);
        var zeros = chars([0, 0, 0, 0]);
        if (zerosKind === 'string') {
            zeros = JString.$new.overload('[C').call(JString, zeros).toCharArray();
        }
        send({ type: 'info', text: label + ' arg4 length=' + ReflectArray.getLength.overload('java.lang.Object').call(ReflectArray, zeros) });
        method.call(Klass, chars([11724, 17579, 59459, 14675]), 1128573741, chars([47141, 43687, 10993, 7833, 37971]), zeros,
                    String.fromCharCode(21480), out);
        send({ type: 'info', text: label + ' ok, out[0]=' + JSON.stringify(out[0]) + ' arrays=' + Arrays.toString.overload('[Ljava.lang.Object;').call(Arrays, out) });
    } catch (e) {
        send({ type: 'info', text: label + ' ERR ' + String(e).slice(0, 400) + ' @ ' + String(e.stack).slice(0, 200) });
    }
}

setTimeout(function () {
    Java.perform(function () {
        attempt('A reflective', 'reflect');
        attempt('B via String', 'string');
        send({ type: 'done' });
    });
}, 500);
