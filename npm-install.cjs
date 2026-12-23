const { execSync } = require('child_process');
const path = require('path');
const npmCli = path.join(path.dirname(process.execPath), 'node_modules', 'npm', 'bin', 'npm-cli.js');
try {
    execSync(`"${process.execPath}" "${npmCli}" install`, {
        cwd: path.resolve(__dirname, 'frontend'),
        stdio: 'inherit',
        timeout: 120000
    });
} catch(e) {
    console.error('npm install failed:', e.message);
}