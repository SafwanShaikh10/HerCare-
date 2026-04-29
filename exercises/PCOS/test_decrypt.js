const fs = require('fs');
const { getDriveService } = require('./server.js');
const crypto = require('crypto');

const ALGORITHM = 'aes-256-gcm';
const MASTER_KEY = crypto.scryptSync(process.env.MASTER_PASSWORD || 'default_secure_password', 'salt', 32);

function decryptBuffer(encryptedData) {
    const {
        ciphertext, file_iv, file_auth_tag,
        encrypted_file_key, key_iv, key_auth_tag
    } = encryptedData;

    // 1. Decrypt per-file key with MASTER_KEY
    const keyDecipher = crypto.createDecipheriv(ALGORITHM, MASTER_KEY, Buffer.from(key_iv, 'hex'));
    keyDecipher.setAuthTag(Buffer.from(key_auth_tag, 'hex'));
    const fileKey = Buffer.concat([
        keyDecipher.update(Buffer.from(encrypted_file_key, 'hex')),
        keyDecipher.final()
    ]);

    // 2. Decrypt ciphertext with fileKey
    const fileDecipher = crypto.createDecipheriv(ALGORITHM, fileKey, Buffer.from(file_iv, 'hex'));
    fileDecipher.setAuthTag(Buffer.from(file_auth_tag, 'hex'));
    const decryptedBuffer = Buffer.concat([
        fileDecipher.update(Buffer.from(ciphertext, 'hex')),
        fileDecipher.final()
    ]);

    return decryptedBuffer;
}

async function run() {
    try {
        const userId = '8dcae368-e7de-4f98-800b-26b73f806549';
        const users = JSON.parse(fs.readFileSync('users.json', 'utf8'));
        const u = users.find(user => user.id === userId);
        const item = u.vault[0]; // first vault item

        console.log("Fetching item:", item.name, "Drive ID:", item.drive_file_id);

        const { drive } = await getDriveService(userId);
        
        const driveRes = await drive.files.get(
            { fileId: item.drive_file_id, alt: 'media' },
            { responseType: 'arraybuffer' }
        );

        console.log("Downloaded from drive, buffer size:", driveRes.data.byteLength);

        // Try decrypting
        const decrypted = decryptBuffer({
            ciphertext: Buffer.from(driveRes.data).toString('hex'),
            file_iv: item.file_iv,
            file_auth_tag: item.file_auth_tag,
            encrypted_file_key: item.encrypted_file_key,
            key_iv: item.key_iv,
            key_auth_tag: item.key_auth_tag
        });

        console.log("Decrypted successfully! Size:", decrypted.length);
    } catch (e) {
        console.error("Test Error:", e);
    }
}
run();
