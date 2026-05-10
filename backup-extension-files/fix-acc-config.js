const fs = require('fs');

// Read from current process env (already parsed by shell)
const envValue = process.env.ACC_PRODUCT_CONFIG_V2;
if (!envValue) {
  console.log('ERROR: ACC_PRODUCT_CONFIG_V2 not in env');
  process.exit(1);
}

const config = JSON.parse(envValue);
console.log('Current productFeatures:', JSON.stringify(config.productFeatures));

// Add CustomModelsJSON: true
config.productFeatures.CustomModelsJSON = true;
console.log('Updated productFeatures:', JSON.stringify(config.productFeatures));

// Now write the updated /etc/profile
// We need to replace the export line with new value
const profile = fs.readFileSync('/etc/profile', 'utf8');
const lines = profile.split('\n');
const oldLineIdx = lines.findIndex(l => l.startsWith('export ACC_PRODUCT_CONFIG_V2='));

if (oldLineIdx === -1) {
  console.log('ERROR: export line not found in /etc/profile');
  process.exit(1);
}

// Build new export line - escape for double-quoted shell string
const newJsonStr = JSON.stringify(config);
// For shell double quotes: escape " $ \ `
const escaped = newJsonStr.replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\$/g, '\\$').replace(/`/g, '\\`');
const newLine = 'export ACC_PRODUCT_CONFIG_V2="' + escaped + '"';

lines[oldLineIdx] = newLine;
fs.writeFileSync('/etc/profile', lines.join('\n'));
console.log('SUCCESS: /etc/profile updated');
console.log('New line starts with:', newLine.substring(0, 80) + '...');
