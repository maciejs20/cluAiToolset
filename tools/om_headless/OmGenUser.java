// OmGenUser: runs the Object Manager script generator without the GUI and writes the generated Lua of every script
// to <out>/<CLU name>/<script>.lua, and the event handler functions of every controller (the part of om.lua built
// from event commands) to <out>/<CLU name>/_events.lua. Usage: java ... OmGenUser.java <project>/system.xml <out_dir>
// Script sources are read from <project>/scripts/<CLU name>/<script>.lua (OM keeps them in its workspace, so the
// content is injected before generation). Prints "ok=<n> fail=<n>" and one FAIL/NOSRC line per problem.
import java.io.*; import java.util.*; import java.lang.reflect.*;
import com.grenton.om.model.*; import com.grenton.om.model.service.*; import com.grenton.om.configurations.*;

public class OmGenUser {
  public static void main(String[] a) throws Exception {
    TreeModel tm = TreeModel.getInstance();
    tm.reloadTree(new File(a[0]), null);
    Method gen = FilesGeneratorFacade.class.getDeclaredMethod("a", Script.class, CLU.class);
    gen.setAccessible(true);
    Map<String, CLU> clus = new HashMap<>();
    for (Object o : tm.getAllClu()) clus.put(((CLU) o).getName(), (CLU) o);
    File scriptsRoot = new File(new File(a[0]).getParentFile(), "scripts");
    int ok = 0, fail = 0;
    for (Object o : tm.getTreeObjectList()) {
      TreeObject t = (TreeObject) o;
      Object so = t.getSpecificObject();
      if (!(so instanceof Script)) continue;
      CLU clu = owningClu(t, clus);
      if (clu == null) continue;
      File srcf = new File(new File(scriptsRoot, clu.getName()), t.getName() + ".lua");
      if (!srcf.exists()) { System.out.println("NOSRC " + srcf); fail++; continue; }
      ((Script) so).setContent(new String(java.nio.file.Files.readAllBytes(srcf.toPath()), "UTF-8"));
      File dir = new File(a[1], clu.getName());
      dir.mkdirs();
      try {
        List lines = (List) gen.invoke(null, so, clu);
        try (PrintWriter w = new PrintWriter(new File(dir, t.getName() + ".lua"), "UTF-8")) {
          for (Object l : lines) w.println(l);
        }
        ok++;
      } catch (InvocationTargetException e) {
        fail++;
        System.out.println("FAIL " + clu.getName() + "/" + t.getName() + ": " + e.getCause());
      }
    }
    Method events = FilesGeneratorFacade.class.getDeclaredMethod("e", CLU.class);
    events.setAccessible(true);
    for (CLU clu : clus.values()) {
      File dir = new File(a[1], clu.getName());
      if (!dir.isDirectory()) continue;
      try {
        List lines = (List) events.invoke(null, clu);
        try (PrintWriter w = new PrintWriter(new File(dir, "_events.lua"), "UTF-8")) {
          for (Object l : lines) w.println(l);
        }
        ok++;
      } catch (InvocationTargetException e) {
        fail++;
        System.out.println("FAIL " + clu.getName() + "/_events: " + e.getCause());
      }
    }
    System.out.println("ok=" + ok + " fail=" + fail);
  }

  // owningClu: nearest ancestor tree node whose name is a controller of the project, or null
  static CLU owningClu(TreeObject t, Map<String, CLU> clus) {
    TreeObject p = t.getParent();
    while (p != null) {
      if (clus.containsKey(p.getName())) return clus.get(p.getName());
      p = p.getParent();
    }
    return null;
  }
}
