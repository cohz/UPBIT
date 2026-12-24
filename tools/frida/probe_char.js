// Checks how char arrays and char values that contain NUL reach Java through
// Frida, using the real decryptor of the PubInfo URL builder as the test.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

function show(label, fn) {
    try {
        send({ type: 'info', text: label + ': ' + fn() });
    } catch (e) {
        send({ type: 'info', text: label + ' ERR ' + String(e).slice(0, 260) });
    }
}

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

setTimeout(function () {
    Java.perform(function () {
        var JString = Java.use('java.lang.String');
        var Character = Java.use('java.lang.Character');
        var ReflectArray = Java.use('java.lang.reflect.Array');

        show('string path length', function () {
            return JString.$new(String.fromCharCode(0, 65, 0, 8364)).toCharArray().length;
        });
        show('reflective char[]', function () {
            var a = chars([0, 65, 0, 8364]);
            var get = ReflectArray.getChar.overload('java.lang.Object', 'int');
            return ReflectArray.getLength.overload('java.lang.Object').call(ReflectArray, a) + ' [' + get.call(ReflectArray, a, 0) + ',' + get.call(ReflectArray, a, 1) + ',' + get.call(ReflectArray, a, 3) + ']';
        });
        show('Character box 0', function () {
            return Character.$new.overload('char').call(Character, String.fromCharCode(0)).charValue();
        });
        show('toCharArray round trip', function () {
            var a = chars([0, 0, 0, 0]);
            return JString.$new.overload('[C').call(JString, a).length();
        });

        var Klass = Java.use('j.XeY1');
        var method = Klass.a.overload('[C', 'int', '[C', '[C', 'char', '[Ljava.lang.Object;');
        var key = [11724, 17579, 59459, 14675], data = [47141, 43687, 10993, 7833, 37971];

        function call(label, zeros, ch) {
            show(label, function () {
                var out = Java.array('java.lang.Object', [null]);
                method.call(Klass, chars(key), 1128573741, chars(data), zeros, ch, out);
                return JSON.stringify(out[0]);
            });
        }
        call('decrypt, zeros from string', JString.$new(String.fromCharCode(0, 0, 0, 0)).toCharArray(), String.fromCharCode(21480));
        call('decrypt, zeros reflective', chars([0, 0, 0, 0]), String.fromCharCode(21480));
        call('decrypt, char boxed', chars([0, 0, 0, 0]), Character.$new.overload('char').call(Character, String.fromCharCode(21480)));
        send({ type: 'done' });
    });
}, 500);
