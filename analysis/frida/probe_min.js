// Minimal probe: reports the process it runs in.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
send({ type: 'info', text: 'agent loaded in pid ' + Process.id + ' (' + Process.arch + '), threads ' + Process.getNumThreads() });
try {
    Java.perform(function () {
        send({ type: 'info', text: 'java ok, current thread: ' + Java.use('java.lang.Thread').currentThread().getName() });
    });
} catch (e) {
    send({ type: 'info', text: 'java ERR ' + String(e).slice(0, 200) });
}
send({ type: 'done' });
