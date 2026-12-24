// Reports the Android framework values that the obfuscated call sites use:
// ViewConfiguration sizes, mirroring and a few static helpers.
//
// Frida 17 does not bundle the Java bridge; the host prepends it as `bridge`.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

setTimeout(function () {
    Java.perform(function () {
        var out = {};
        try {
            var ActivityThread = Java.use('android.app.ActivityThread');
            var app = ActivityThread.currentApplication();
            var ctx = app.getApplicationContext();
            var VC = Java.use('android.view.ViewConfiguration');
            var vc = VC.get(ctx);
            var inst = ['getScaledFadingEdgeLength', 'getScaledEdgeSlop', 'getScaledScrollBarSize', 'getScaledTouchSlop',
                        'getScaledWindowTouchSlop', 'getScaledDoubleTapSlop', 'getScaledPagingTouchSlop', 'getScaledHoverSlop',
                        'getScaledMinimumFlingVelocity', 'getScaledMaximumFlingVelocity', 'getScaledLongPressTimeout',
                        'getScaledTapTimeout', 'getScaledJumpTapTimeout', 'getScaledDoubleTapTimeout', 'getScaledGlobalActionKeyTimeout'];
            for (var i = 0; i < inst.length; i++) {
                try { out[inst[i]] = vc[inst[i]](); } catch (e) { out[inst[i]] = 'err'; }
            }
            var stat = ['getFadingEdgeLength', 'getEdgeSlop', 'getScrollBarSize', 'getTouchSlop', 'getWindowTouchSlop',
                        'getMaximumDrawingCacheSize', 'getDoubleTapSlop', 'getPagingTouchSlop', 'getHoverSlop',
                        'getScrollDefaultDelay', 'getMaximumFlingVelocity', 'getMinimumFlingVelocity', 'getLongPressTimeout',
                        'getKeyRepeatDelay', 'getTapTimeout', 'getZoomControlsTimeout', 'getDoubleTapTimeout',
                        'getJumpTapTimeout', 'getKeyRepeatTimeout', 'getGlobalActionKeyTimeout', 'getDoubleTapMinTime',
                        'getScaledScrollFactor', 'getAmbiguousGestureMultiplier'];
            for (var j = 0; j < stat.length; j++) {
                try { out['static.' + stat[j]] = VC[stat[j]](); } catch (e) { out['static.' + stat[j]] = 'err'; }
            }
            var m = ctx.getResources().getDisplayMetrics();
            out.density = m.density.value; out.widthPixels = m.widthPixels.value; out.heightPixels = m.heightPixels.value;
            out.densityDpi = m.densityDpi.value;
            out.sdk = Java.use('android.os.Build$VERSION').SDK_INT.value;
        } catch (e1) { out.appError = String(e1).slice(0, 200); }
        try {
            var AC = Java.use('android.text.AndroidCharacter');
            out.mirror48 = AC.getMirror(48); out.mirror65 = AC.getMirror(65); out.mirror40 = AC.getMirror(40);
            out.bitsPerPixel0 = Java.use('android.graphics.ImageFormat').getBitsPerPixel(0);
            out.gidEmpty = Java.use('android.os.Process').getGidForName('');
            out.uidEmpty = Java.use('android.os.Process').getUidForName('');
            out.keycodeEmpty = Java.use('android.view.KeyEvent').keyCodeFromString('');
            out.deadChar = Java.use('android.view.KeyEvent').getDeadChar(0, 0);
            out.minVolume = Java.use('android.media.AudioTrack').getMinVolume();
            out.maxVolume = Java.use('android.media.AudioTrack').getMaxVolume();
            out.trimmed = Java.use('android.text.TextUtils').getTrimmedLength('');
            out.defaultSize = Java.use('android.view.View').getDefaultSize(0, 0);
            out.lastIdx = Java.use('android.text.TextUtils').lastIndexOf('', 48, 0, 0);
        } catch (e2) { out.helperError = String(e2).slice(0, 200); }
        send({ type: 'probe', text: JSON.stringify(out) });
    });
}, 1500);
