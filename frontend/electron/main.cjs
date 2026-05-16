const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const fs = require('fs');

let mainWindow;
let backendProcess;

const isDev = !app.isPackaged;
const BACKEND_PORT = 8000;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      nodeIntegration: false,
      contextIsolation: true,
    },
  });

  if (isDev) {
    mainWindow.loadURL('http://localhost:5173'); // Default Vite port
    mainWindow.webContents.openDevTools();
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'));
  }
}

function startBackend() {
  if (isDev) {
    console.log('In Dev mode, please run backend manually or via separate script');
    return;
  }

  // Path to the backend executable
  // In production, it should be in resources/backend/
  let backendPath = path.join(process.resourcesPath, 'backend', 'storybegin-backend');
  
  if (process.platform === 'win32') {
    backendPath += '.exe';
  }

  console.log('Starting backend from:', backendPath);

  if (fs.existsSync(backendPath)) {
    backendProcess = spawn(backendPath, [], {
      cwd: path.dirname(backendPath), // Set CWD to backend dir so it finds the DB/Resources
    });

    backendProcess.stdout.on('data', (data) => {
      console.log(`Backend stdout: ${data}`);
    });

    backendProcess.stderr.on('data', (data) => {
      console.error(`Backend stderr: ${data}`);
    });
    
    backendProcess.on('close', (code) => {
        console.log(`Backend process exited with code ${code}`);
    });

  } else {
    console.error('Backend executable not found at:', backendPath);
  }
}

app.whenReady().then(() => {
  startBackend();
  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('will-quit', () => {
  if (backendProcess) {
    backendProcess.kill();
  }
});
