// Session agent: calls the string decryptors of many classes with the
// arguments computed statically (callsites/all_calls.json) and reports the
// returned strings. No hooks are installed: only the decryptors are invoked.
//
// The host posts every batch with a 'start' message whose payload is
// {batch, base, jobs, only, avoid}: job number base + i is jobs[i]; only
// (or null) narrows the job numbers; avoid lists "class|types" keys that
// must not be invoked (a previous call of that decryptor never returned).
// Before every job a 'job' message is sent, so the host knows which job the
// agent is in when it stops hearing from it.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

var JVM = { 'byte[]': '[B', 'short[]': '[S', 'int[]': '[I', 'char[]': '[C', 'boolean[]': '[Z', 'long[]': '[J' };

function log(batch, text) {
    send({ type: 'info', batch: batch, text: String(text) });
}

function jvmName(t) {
    return JVM[t] || t;
}

var ReflectArray = null;
var CharType = null;

// char arrays are built by reflection: a Java String made from a JS string
// stops at the first NUL, and most key arrays here contain NULs.
function chars(values) {
    var array = ReflectArray.newInstance.overload('java.lang.Class', 'int').call(ReflectArray, CharType, values.length);
    var setter = ReflectArray.setChar.overload('java.lang.Object', 'int', 'char');
    for (var i = 0; i < values.length; i++) {
        setter.call(ReflectArray, array, i, String.fromCharCode(values[i]));
    }
    return array;
}

// Finds the declared method with the wanted parameter types (the last one is Object[]).
// Only a decryptor with key arguments may be located by its parameter types alone.
function findWrapper(Klass, name, types) {
    var methods = Klass.class.getDeclaredMethods();
    var friTypes = [];
    for (var k = 0; k < types.length; k++) {
        friTypes.push(jvmName(types[k]));
    }
    friTypes.push('[Ljava.lang.Object;');
    for (var pass = 0; pass < 2; pass++) {
        for (var i = 0; i < methods.length; i++) {
            if (pass === 0 && String(methods[i].getName()) !== name) {
                continue;
            }
            if (pass === 1 && types.length === 0) {
                continue;
            }
            var ps = methods[i].getParameterTypes();
            if (ps.length !== types.length + 1) {
                continue;
            }
            var ok = true;
            for (var j = 0; j < types.length; j++) {
                if (String(ps[j].getName()) !== jvmName(types[j])) {
                    ok = false;
                    break;
                }
            }
            if (!ok || String(ps[types.length].getName()) !== '[Ljava.lang.Object;') {
                continue;
            }
            return Klass[String(methods[i].getName())].overload.apply(Klass[String(methods[i].getName())], friTypes);
        }
    }
    return null;
}

function run(p) {
    var batch = p.batch;
    var jobs = p.jobs;
    var base = p.base | 0;
    var only = p.only || null;
    var avoid = {};
    for (var a = 0; a < p.avoid.length; a++) {
        avoid[p.avoid[a]] = true;
    }
    Java.perform(function () {
        var Arrays = Java.use('java.util.Arrays');
        ReflectArray = Java.use('java.lang.reflect.Array');
        CharType = Java.use('java.lang.Character').TYPE.value;
        var loader = Java.classFactory.loader;
        if (loader === null) {
            loader = Java.use('java.lang.ClassLoader').getSystemClassLoader();
        }
        var okCalls = 0, errCalls = 0;
        for (var i = 0; i < jobs.length; i++) {
            var e = base + i;
            if (only !== null && only.indexOf(e) < 0) {
                continue;
            }
            var entry = jobs[i];
            if (avoid[entry.cls + '|' + entry.types.join(',')]) {
                continue;
            }
            send({ type: 'job', batch: batch, idx: e, cls: entry.cls, method: entry.method, types: entry.types });
            try {
                var Klass = Java.use(entry.cls);
                try {
                    Java.use('java.lang.Class').forName.overload('java.lang.String', 'boolean', 'java.lang.ClassLoader')
                        .call(Java.use('java.lang.Class'), entry.cls, true, loader);
                } catch (initErr) {
                    log(batch, entry.cls + ' init: ' + String(initErr).slice(0, 120));
                }
                var wrapper = findWrapper(Klass, entry.method, entry.types);
                if (wrapper === null) {
                    log(batch, entry.cls + ': decryptor ' + entry.method + '(' + entry.types.join(',') + ') not found');
                    continue;
                }
                for (var c = 0; c < entry.calls.length; c++) {
                    var call = entry.calls[c];
                    var lines = call[0];
                    var step = 'box';
                    try {
                        var boxed = [];
                        for (var j = 0; j < entry.types.length; j++) {
                            var t = entry.types[j];
                            var v = call[j + 1];
                            if (v === null) {
                                boxed.push(null);
                            } else if (t === 'boolean') {
                                boxed.push(v ? true : false);
                            } else if (t === 'int[]') {
                                boxed.push(Java.array('int', v));
                            } else if (t === 'short[]') {
                                boxed.push(Java.array('short', v));
                            } else if (t === 'byte[]') {
                                boxed.push(Java.array('byte', v));
                            } else if (t === 'char[]') {
                                boxed.push(chars(v));
                            } else if (t === 'long[]') {
                                boxed.push(Java.array('long', v));
                            } else if (t === 'char') {
                                boxed.push(String.fromCharCode(v));
                            } else {
                                boxed.push(v);
                            }
                        }
                        step = 'out';
                        var out = Java.array('java.lang.Object', [null]);
                        boxed.push(out);
                        step = 'invoke';
                        wrapper.call.apply(wrapper, [Klass].concat(boxed));
                        step = 'read';
                        // neither the JS handle of the array made here nor java.lang.reflect.Array.get
                        // shows what Java stored; Arrays.toString does.
                        var s = Arrays.toString.overload('[Ljava.lang.Object;').call(Arrays, out);
                        var r = (s === null) ? null : String(s);
                        if (r === '[null]') {
                            r = null;
                        } else if (r !== null && r.length >= 2 && r.charAt(0) === '[' && r.charAt(r.length - 1) === ']') {
                            r = r.substring(1, r.length - 1);
                        }
                        send({ type: 'str', batch: batch, cls: entry.cls, method: entry.method, lines: lines,
                               text: r === null ? null : String(r) });
                        okCalls++;
                    } catch (callErr) {
                        send({ type: 'err', batch: batch, cls: entry.cls, method: entry.method, lines: lines, step: step,
                               text: String(callErr).slice(0, 160) });
                        errCalls++;
                    }
                }
            } catch (classErr) {
                log(batch, entry.cls + ': ' + String(classErr).slice(0, 160));
            }
            if ((i + 1) % 100 === 0) {
                send({ type: 'progress', batch: batch, done: i + 1, total: jobs.length, ok: okCalls, err: errCalls });
            }
        }
        send({ type: 'done', batch: batch, from: base, jobs: jobs.length, ok: okCalls, err: errCalls });
    });
}

function onStart(message) {
    recv('start', onStart);
    run(message.payload);
}
recv('start', onStart);
