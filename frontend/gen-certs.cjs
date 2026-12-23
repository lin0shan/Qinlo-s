/* 生成 Node.js 兼容的自签名 SSL 证书，用于 Vite 开发服务器 */
const selfsigned = require('selfsigned');
const fs = require('fs');
const path = require('path');

const certsDir = path.join(__dirname, 'certs');
fs.mkdirSync(certsDir, { recursive: true });

(async () => {
  const attrs = [
    { name: 'commonName', value: 'localhost' },
    { name: 'countryName', value: 'CN' },
    { name: 'organizationName', value: 'Qinlo-s' },
  ];

  const options = {
    keyType: 'rsa',
    keySize: 2048,
    algorithm: 'sha256',
    extensions: [
      {
        name: 'basicConstraints',
        cA: false,
        critical: true,
      },
      {
        name: 'keyUsage',
        digitalSignature: true,
        keyEncipherment: true,
        critical: true,
      },
      {
        name: 'extKeyUsage',
        serverAuth: true,
      },
      {
        name: 'subjectAltName',
        altNames: [
          { type: 2, value: 'localhost' },
          { type: 7, ip: '127.0.0.1' },
        ],
      },
    ],
  };

  try {
    const pems = await selfsigned.generate(attrs, options);

    fs.writeFileSync(path.join(certsDir, 'localhost-key.pem'), pems.private);
    fs.writeFileSync(path.join(certsDir, 'localhost.pem'), pems.cert);

    console.log('SSL 证书生成成功');
    console.log('  私钥: certs/localhost-key.pem');
    console.log('  证书: certs/localhost.pem');
    console.log('  指纹: ' + pems.fingerprint);
  } catch (err) {
    console.error('证书生成失败:', err.message);
    process.exit(1);
  }
})();
