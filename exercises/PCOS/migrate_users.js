/**
 * One-time migration script: encrypts all plaintext PII fields in users.json.
 * Fields already encrypted (objects with { content, iv, tag }) are skipped.
 * Run once: node migrate_users.js
 */

require('dotenv').config();
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const MASTER_KEY = Buffer.from(
    process.env.MASTER_KEY || '2db077ef4fabf1fee757f4aff03c01d6aa70d492ac02f51cd4a40ded2f8a6052b',
    'hex'
);
const ALGORITHM = 'aes-256-gcm';
const usersFile = path.join(__dirname, 'users.json');

function encryptData(data) {
    if (data === null || data === undefined) return data;
    const text = typeof data === 'object' ? JSON.stringify(data) : String(data);
    const iv = crypto.randomBytes(12);
    const cipher = crypto.createCipheriv(ALGORITHM, MASTER_KEY, iv);
    const encrypted = Buffer.concat([cipher.update(text, 'utf8'), cipher.final()]);
    const authTag = cipher.getAuthTag();
    return {
        content: encrypted.toString('hex'),
        iv: iv.toString('hex'),
        tag: authTag.toString('hex'),
        isObject: typeof data === 'object'
    };
}

function isEncrypted(value) {
    return value && typeof value === 'object' && value.content && value.iv && value.tag;
}

const PII_FIELDS = ['name', 'email', 'phone', 'age', 'height', 'weight', 'bloodGroup', 'address', 'profilePic'];
const SENSITIVE_FIELDS = ['driveTokens']; // OAuth tokens

let users;
try {
    users = JSON.parse(fs.readFileSync(usersFile, 'utf8'));
} catch (e) {
    console.error('Failed to read users.json:', e.message);
    process.exit(1);
}

let migrated = 0;

users = users.map(user => {
    let changed = false;

    // Encrypt standard PII fields
    for (const field of PII_FIELDS) {
        if (user[field] !== undefined && user[field] !== null && !isEncrypted(user[field])) {
            console.log(`  [${user.id}] Encrypting field: ${field}`);
            user[field] = encryptData(user[field]);
            changed = true;
        }
    }

    // Encrypt sensitive fields (driveTokens)
    for (const field of SENSITIVE_FIELDS) {
        if (user[field] !== undefined && user[field] !== null && !isEncrypted(user[field])) {
            console.log(`  [${user.id}] Encrypting sensitive field: ${field}`);
            user[field] = encryptData(user[field]);
            changed = true;
        }
    }

    if (changed) migrated++;
    return user;
});

fs.writeFileSync(usersFile, JSON.stringify(users, null, 2));
console.log(`\nMigration complete. ${migrated} user(s) updated.`);
console.log('All plaintext PII in users.json is now encrypted.');
