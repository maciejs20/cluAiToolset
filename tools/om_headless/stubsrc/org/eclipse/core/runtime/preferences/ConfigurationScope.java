package org.eclipse.core.runtime.preferences;
import org.eclipse.core.runtime.IPath; import org.eclipse.core.runtime.Path;
import org.osgi.service.prefs.Preferences;
public final class ConfigurationScope implements IScopeContext {
  public static final String SCOPE = "configuration";
  public static final IScopeContext INSTANCE = new ConfigurationScope();
  public ConfigurationScope() {}
  public String getName() { return SCOPE; }
  public IEclipsePreferences getNode(String q) { return null; }
  public IPath getLocation() { return new Path(System.getProperty("om.config")); }
}
