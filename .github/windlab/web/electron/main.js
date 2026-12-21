// Minimal Electron fixture: same page as Chrome, forced scale factor and DIP geometry from env.
const { app, BrowserWindow } = require('electron');
app.commandLine.appendSwitch('force-device-scale-factor', process.env.CUA_ELECTRON_SCALE || '1.25');
app.commandLine.appendSwitch('force-renderer-accessibility');
const g = (process.env.CUA_ELECTRON_GEOM || '420,10,300,280').split(',').map(Number);
app.whenReady().then(() => {
  app.setAccessibilitySupportEnabled(true);
  const w = new BrowserWindow({ x: g[0], y: g[1], width: g[2], height: g[3], title: 'CUA9 Electron' });
  w.on('page-title-updated', (e) => e.preventDefault());
  w.loadURL('http://127.0.0.1:8765/page.html?src=electron');
});
