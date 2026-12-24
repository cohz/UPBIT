import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.util.Map;

/**
 * Builds the app's encrypted URL table on a real Android runtime and prints
 * every service / server-mode / URL row, then lists the methods the
 * obfuscation runtime resolved while doing so. Uses reflection only, so it
 * needs no compile-time dependency on the app.
 */
public final class DumpUrls {
    /**
     * The obfuscation runtime loads this library by name, which fails outside an
     * app process, so load it from the given directory first.
     */
    static {
        String dir = System.getenv("APK_LIB");
        if (dir != null && !dir.isEmpty()) {
            // Load every bundled library first; the runtime loads "h555" by name
            // and its initializer may depend on its siblings.
            String[] names = {"liba88016", "libadda0d", "libb38670", "libce1cf4", "libdbd834",
                    "libee1f41", "libg17838", "libh555", "libidcr_scanner", "libj32443", "libsqlcipher"};
            for (String name : names) {
                try {
                    System.load(dir + "/" + name + ".so");
                } catch (Throwable t) {
                    System.out.println("LOAD-ERROR " + name + " " + t);
                }
            }
        }
        // Android's default tmpdir "/tmp" does not exist outside an app sandbox.
        System.setProperty("java.io.tmpdir", "/data/local/tmp");
    }

    private static void dumpUrlTable() throws Exception {
        Class<?> cls = Class.forName("com.dunamu.exchange.common.korea.network.urls.KrUrls");
        Constructor<?> ctor = cls.getDeclaredConstructor();
        ctor.setAccessible(true);
        Object urls = ctor.newInstance();

        Field mapField = null;
        for (Field f : cls.getSuperclass().getDeclaredFields()) {
            if (Map.class.isAssignableFrom(f.getType())) {
                mapField = f;
            }
        }
        if (mapField == null) {
            throw new IllegalStateException("no map field in " + cls.getSuperclass());
        }
        mapField.setAccessible(true);
        Map<Object, Map<Object, String>> outer = (Map<Object, Map<Object, String>>) mapField.get(urls);
        for (Map.Entry<Object, Map<Object, String>> service : outer.entrySet()) {
            for (Map.Entry<Object, String> mode : service.getValue().entrySet()) {
                System.out.println("URL\t" + service.getKey() + "\t" + mode.getKey() + "\t" + mode.getValue());
            }
        }
    }

    /** Prints every entry of the runtime's reflection cache (hash -> member). */
    private static void dumpRuntimeCache() {
        for (String name : new String[] {"j.xKmt", "j.xKmt_1", "j.catQ"}) {
            Class<?> cls;
            try {
                cls = Class.forName(name);
            } catch (Throwable t) {
                continue;
            }
            for (Field f : cls.getDeclaredFields()) {
                if (!Modifier.isStatic(f.getModifiers()) || !Map.class.isAssignableFrom(f.getType())) {
                    continue;
                }
                f.setAccessible(true);
                Map<?, ?> map;
                try {
                    map = (Map<?, ?>) f.get(null);
                } catch (Throwable t) {
                    continue;
                }
                if (map == null) {
                    continue;
                }
                for (Map.Entry<?, ?> e : map.entrySet()) {
                    System.out.println("CACHE\t" + name + "." + f.getName() + "\t" + e.getKey() + "\t" + e.getValue());
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        try {
            dumpUrlTable();
        } catch (Throwable t) {
            System.out.println("URLTABLE-ERROR " + t);
            t.printStackTrace(System.out);
        }
        try {
            dumpRuntimeCache();
        } catch (Throwable t) {
            System.out.println("CACHE-ERROR " + t);
        }
    }

    private DumpUrls() {
    }
}
