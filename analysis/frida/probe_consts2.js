// Measures, inside the app process, the Android framework values that the
// obfuscated code mixes into the decryptor arguments.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;

function probe(list) {
    for (var i = 0; i < list.length; i++) {
        try {
            send({ type: 'info', text: list[i][0] + ' = ' + JSON.stringify(list[i][1]()) });
        } catch (e) {
            send({ type: 'info', text: list[i][0] + ' ERR ' + String(e).slice(0, 160) });
        }
    }
}

setTimeout(function () {
    Java.perform(function () {
        var ctx = Java.use('android.app.ActivityThread').currentApplication();
        var VC = Java.use('android.view.ViewConfiguration').get(ctx);
        var ViewConfiguration = Java.use('android.view.ViewConfiguration');
        var KeyEvent = Java.use('android.view.KeyEvent');
        var Process = Java.use('android.os.Process');
        var ELV = Java.use('android.widget.ExpandableListView');
        var TypedValue = Java.use('android.util.TypedValue');
        var TextUtils = Java.use('android.text.TextUtils');
        var View = Java.use('android.view.View');
        var Color = Java.use('android.graphics.Color');
        var Gravity = Java.use('android.view.Gravity');
        var AudioTrack = Java.use('android.media.AudioTrack');
        var AC = Java.use('android.text.AndroidCharacter');
        var Drawable = Java.use('android.graphics.drawable.Drawable');
        var MotionEvent = Java.use('android.view.MotionEvent');
        var SystemClock = Java.use('android.os.SystemClock');
        var ImageFormat = Java.use('android.graphics.ImageFormat');
        var Cdma = null;
        var PointF = Java.use('android.graphics.PointF');

        probe([
            ['ViewConfiguration.getDoubleTapTimeout', function () { return ViewConfiguration.getDoubleTapTimeout(); }],
            ['ViewConfiguration.getScrollBarFadeDuration', function () { return VC.getScrollBarFadeDuration(); }],
            ['ViewConfiguration.getGlobalActionKeyTimeout', function () { return ViewConfiguration.getGlobalActionKeyTimeout(); }],
            ['ViewConfiguration.getTapTimeout', function () { return ViewConfiguration.getTapTimeout(); }],
            ['ViewConfiguration.getMaximumFlingVelocity', function () { return ViewConfiguration.getMaximumFlingVelocity(); }],
            ['ViewConfiguration.getMinimumFlingVelocity', function () { return ViewConfiguration.getMinimumFlingVelocity(); }],
            ['ViewConfiguration.getEdgeSlop', function () { return ViewConfiguration.getEdgeSlop(); }],
            ['ViewConfiguration.getZoomControlsTimeout', function () { return ViewConfiguration.getZoomControlsTimeout(); }],
            ['ViewConfiguration.getJumpTapTimeout', function () { return ViewConfiguration.getJumpTapTimeout(); }],
            ['ViewConfiguration.getWindowTouchSlop', function () { return ViewConfiguration.getWindowTouchSlop(); }],
            ['ViewConfiguration.getFadingEdgeLength', function () { return ViewConfiguration.getFadingEdgeLength(); }],
            ['ViewConfiguration.getTouchSlop', function () { return ViewConfiguration.getTouchSlop(); }],
            ['ViewConfiguration.getKeyRepeatTimeout', function () { return ViewConfiguration.getKeyRepeatTimeout(); }],
            ['ViewConfiguration.getLongPressTimeout', function () { return ViewConfiguration.getLongPressTimeout(); }],
            ['ViewConfiguration.getKeyRepeatDelay', function () { return ViewConfiguration.getKeyRepeatDelay(); }],
            ['ViewConfiguration.getScrollDefaultDelay', function () { return ViewConfiguration.getScrollDefaultDelay(); }],
            ['ViewConfiguration.getPressedStateDuration', function () { return ViewConfiguration.getPressedStateDuration(); }],
            ['ViewConfiguration.getScrollBarSize', function () { return ViewConfiguration.getScrollBarSize(); }],
            ['ViewConfiguration.getMaximumDrawingCacheSize', function () { return VC.getMaximumDrawingCacheSize(); }],
            ['ViewConfiguration.getScrollFriction', function () { return VC.getScrollFriction(); }],
            ['ViewConfiguration.getDeviceGlobalActionKeyTimeout', function () { return ViewConfiguration.getDeviceGlobalActionKeyTimeout(); }],
            ['ViewConfiguration.getDoubleTapMinTime', function () { return ViewConfiguration.getDoubleTapMinTime(); }],
            ['ViewConfiguration.getScaledTouchSlop', function () { return VC.getScaledTouchSlop(); }],
            ['Process.myTid', function () { return Process.myTid(); }],
            ['Process.myPid', function () { return Process.myPid(); }],
            ['Process.myUid', function () { return Process.myUid(); }],
            ['Process.getElapsedCpuTime', function () { return Process.getElapsedCpuTime(); }],
            ['Process.getThreadPriority(myTid)', function () { return Process.getThreadPriority(Process.myTid()); }],
            ['Process.getThreadPriority(0)', function () { return Process.getThreadPriority(0); }],
            ['Process.getGidForName("")', function () { return Process.getGidForName(''); }],
            ['Process.getUidForName("")', function () { return Process.getUidForName(''); }],
            ['Color.rgb(0,0,0)', function () { return Color.rgb(0, 0, 0); }],
            ['Color.blue(0)', function () { return Color.blue(0); }],
            ['Color.argb(0,0,0,0)', function () { return Color.argb(0, 0, 0, 0); }],
            ['Color.alpha(0)', function () { return Color.alpha(0); }],
            ['KeyEvent.normalizeMetaState(0)', function () { return KeyEvent.normalizeMetaState(0); }],
            ['KeyEvent.getMaxKeyCode', function () { return KeyEvent.getMaxKeyCode(); }],
            ['KeyEvent.getModifierMetaStateMask', function () { return KeyEvent.getModifierMetaStateMask(); }],
            ['KeyEvent.getDeadChar(0,0)', function () { return KeyEvent.getDeadChar(0, 0); }],
            ['KeyEvent.keyCodeFromString("")', function () { return KeyEvent.keyCodeFromString(''); }],
            ['KeyEvent.isModifierKey(0)', function () { return KeyEvent.isModifierKey(0); }],
            ['ELV.getPackedPositionGroup(0)', function () { return ELV.getPackedPositionGroup(0); }],
            ['ELV.getPackedPositionForGroup(0)', function () { return ELV.getPackedPositionForGroup(0); }],
            ['ELV.getPackedPositionForChild(0,0)', function () { return ELV.getPackedPositionForChild(0, 0); }],
            ['ELV.getPackedPositionType(0)', function () { return ELV.getPackedPositionType(0); }],
            ['ELV.getPackedPositionChild(0)', function () { return ELV.getPackedPositionChild(0); }],
            ['ELV.getPackedPositionGroup(1)', function () { return ELV.getPackedPositionGroup(1); }],
            ['ELV.getPackedPositionType(1)', function () { return ELV.getPackedPositionType(1); }],
            ['TypedValue.complexToFloat(0)', function () { return TypedValue.complexToFloat(0); }],
            ['TypedValue.complexToFraction(0,0,0)', function () { return TypedValue.complexToFraction(0, 0, 0); }],
            ['PointF.length(0,0)', function () { return PointF.length(0, 0); }],
            ['ImageFormat.getBitsPerPixel(0)', function () { return ImageFormat.getBitsPerPixel(0); }],
            ['Cdma class present', function () { return Java.use('android.telephony.CdmaCellLocation') !== null; }],
            ['SystemClock.currentThreadTimeMillis>0', function () { return SystemClock.currentThreadTimeMillis() > 0; }],
            ['SystemClock.elapsedRealtimeNanos>0', function () { return SystemClock.elapsedRealtimeNanos() > 0; }],
            ['TextUtils.getOffsetBefore("",0)', function () { return TextUtils.getOffsetBefore('', 0); }],
            ['TextUtils.getOffsetAfter("",0)', function () { return TextUtils.getOffsetAfter('', 0); }],
            ['TextUtils.getTrimmedLength("")', function () { return TextUtils.getTrimmedLength(''); }],
            ['TextUtils.getCapsMode("",0,0)', function () { return TextUtils.getCapsMode('', 0, 0); }],
            ['TextUtils.indexOf("",48,0)', function () { return TextUtils.indexOf('', String.fromCharCode(48), 0); }],
            ['TextUtils.indexOf("",48,0,0)', function () { return TextUtils.indexOf('', String.fromCharCode(48), 0, 0); }],
            ['TextUtils.lastIndexOf("",48,0,0)', function () { return TextUtils.lastIndexOf('', String.fromCharCode(48), 0, 0); }],
            ['TextUtils.lastIndexOf("",48,0)', function () { return TextUtils.lastIndexOf('', String.fromCharCode(48), 0); }],
            ['View.combineMeasuredStates(0,0)', function () { return View.combineMeasuredStates(0, 0); }],
            ['View.getDefaultSize(0,0)', function () { return View.getDefaultSize(0, 0); }],
            ['View.resolveSize(0,0)', function () { return View.resolveSize(0, 0); }],
            ['View.resolveSizeAndState(0,0,0)', function () { return View.resolveSizeAndState(0, 0, 0); }],
            ['View.MeasureSpec.getMode(0)', function () { return View.MeasureSpec.getMode(0); }],
            ['View.MeasureSpec.getSize(0)', function () { return View.MeasureSpec.getSize(0); }],
            ['View.MeasureSpec.makeMeasureSpec(0,0)', function () { return View.MeasureSpec.makeMeasureSpec(0, 0); }],
            ['Gravity.getAbsoluteGravity(0,0)', function () { return Gravity.getAbsoluteGravity(0, 0); }],
            ['AudioTrack.getMaxVolume', function () { return AudioTrack.getMaxVolume(); }],
            ['AudioTrack.getMinVolume', function () { return AudioTrack.getMinVolume(); }],
            ['AndroidCharacter.getMirror(65)', function () { return AC.getMirror(String.fromCharCode(65)).charCodeAt(0); }],
            ['AndroidCharacter.getMirror(40)', function () { return AC.getMirror(String.fromCharCode(40)).charCodeAt(0); }],
            ['Drawable.resolveOpacity(0,0)', function () { return Drawable.resolveOpacity(0, 0); }],
            ['MotionEvent.axisFromString("")', function () { return MotionEvent.axisFromString(''); }],
            ['MotionEvent.axisFromString("AXIS_X")', function () { return MotionEvent.axisFromString('AXIS_X'); }]
        ]);
        send({ type: 'done' });
    });
}, 500);
