require('dotenv').config();
const express = require('express');
const multer = require('multer');
const cors = require('cors');
const bodyParser = require('body-parser');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { google } = require('googleapis');
const session = require('express-session');
const stream = require('stream');
const bcrypt = require('bcrypt');
const nodemailer = require('nodemailer');

const app = express();
const PORT = process.env.PORT || 3000;

// Logging helper to write to file
const logFile = path.join(__dirname, 'server.log');
function logDebug(msg) {
    const timestamp = new Date().toISOString();
    const formatted = `[${timestamp}] ${msg}\n`;
    console.log(msg);
    fs.appendFileSync(logFile, formatted);
}

logDebug('>>> SERVER STARTING: SECURE VAULT v3.2 (File Logging Active) <<<');

// Encryption Constants
if (!process.env.MASTER_KEY || process.env.MASTER_KEY === '2db077ef4fabf1fee757f4aff03c01d6aa70d492ac02f51cd4a40ded2f8a6052b') {
    console.warn('⚠️ WARNING: Using default or missing MASTER_KEY. Please update .env for production security.');
}
if (process.env.GOOGLE_CLIENT_ID === 'YOUR_CLIENT_ID_HERE') {
    console.error('❌ ERROR: GOOGLE_CLIENT_ID is still set to placeholder. OAuth will fail.');
}

const MASTER_KEY = Buffer.from(process.env.MASTER_KEY || '2db077ef4fabf1fee757f4aff03c01d6aa70d492ac02f51cd4a40ded2f8a6052b', 'hex');
const ALGORITHM = 'aes-256-gcm';

// Middleware
app.use(cors({ origin: true, credentials: true })); // Allow credentials for session cookies
app.use(bodyParser.json());
app.use(session({
    secret: process.env.SESSION_SECRET || 'pcos-vault-secret',
    resave: false,
    saveUninitialized: false,
    cookie: { secure: false, httpOnly: true, maxAge: 24 * 60 * 60 * 1000 } // 1 day
}));

// Serve static files from current directory
app.use(express.static(__dirname));
app.use('/uploads', express.static(path.join(__dirname, 'uploads')));

app.get('/health', (req, res) => res.json({ status: 'ok', serverTime: new Date().toISOString(), driveConfigured: process.env.GOOGLE_CLIENT_ID !== 'YOUR_CLIENT_ID_HERE' }));

app.get('/', (req, res) => res.redirect('/login.html'));

// --- Google Drive OAuth & Folder Management (Moved up) ---

// 1. Connect to Drive
app.get('/drive/connect', (req, res) => {
    if (!req.session.userId) {
        return res.status(401).send('Please log in first.');
    }

    const state = crypto.randomBytes(32).toString('hex');
    req.session.oauthState = state;
    console.log(`[OAuth] Initiating connect. State generated: ${state}`);
    console.log(`[Session] ID: ${req.sessionID}`);

    const url = driveClient.generateAuthUrl({
        access_type: 'offline',
        scope: DRIVE_SCOPE,
        state: state,
        prompt: 'consent'
    });
    req.session.save((err) => {
        if (err) {
            console.error('[Session] Save error:', err);
            return res.status(500).send('Session error');
        }
        res.redirect(url);
    });
});

// 2. Drive Callback
app.get('/drive/callback', async (req, res) => {
    const { code, state } = req.query;
    const sessionState = req.session.oauthState;
    const userId = req.session.userId;

    console.log(`[OAuth] Callback received. Received state: ${state}, Session state: ${sessionState}, User ID: ${userId}`);
    console.log(`[Session] ID: ${req.sessionID}`);

    if (!userId) {
        return res.status(401).send('Session expired or user not logged in. Please re-authenticate.');
    }

    if (!state || state !== sessionState) {
        console.error('[OAuth] State mismatch or missing. Possible CSRF or Session cookie loss.');
        return res.status(403).send('Invalid state parameter (CSRF protection failed). Please ensure cookies are enabled.');
    }

    try {
        const { tokens } = await driveClient.getToken(code);
        driveClient.setCredentials(tokens);

        // Store tokens in session for immediate use
        req.session.tokens = tokens;

        // Initialize Folders
        const folderInfo = await initializeVaultFolders(driveClient);
        req.session.driveFolders = folderInfo;

        // Persist to users.json — encrypt driveTokens before saving
        fs.readFile(usersFile, 'utf8', (err, data) => {
            if (err) return console.error('Error reading users for token persistence');
            let users = JSON.parse(data);
            const userIndex = users.findIndex(u => u.id === userId);

            if (userIndex !== -1) {
                users[userIndex].driveTokens = encryptData(tokens); // AES-256-GCM encrypted
                users[userIndex].driveFolders = folderInfo;

                fs.writeFile(usersFile, JSON.stringify(users, null, 2), (err) => {
                    if (err) console.error('Error saving drive metadata to users.json');
                });
            }
        });

        res.send(`
            <script>
                alert('Google Drive connected successfully!');
                window.location.href = '/pink-pcos-companion-ui.html';
            </script>
        `);
    } catch (error) {
        console.error('OAuth Callback Error:', error);
        res.status(500).send('Authentication failed: ' + error.message);
    }
});

// 3. Drive Status
app.get('/drive/status', (req, res) => {
    const userId = req.session.userId;
    if (!userId) return res.json({ connected: false });

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });
        const users = JSON.parse(data);
        const user = users.find(u => u.id === userId);

        const connected = !!(req.session.tokens || (user && user.driveTokens));
        const foldersReady = !!(req.session.driveFolders || (user && user.driveFolders));

        res.json({ connected, foldersReady });
    });
});

// 4. Revoke Access
app.get('/drive/revoke', async (req, res) => {
    const userId = req.session.userId;
    if (!userId) return res.status(401).send('Not logged in');

    try {
        fs.readFile(usersFile, 'utf8', async (err, data) => {
            if (err) return res.status(500).send('Server error');
            let users = JSON.parse(data);
            const userIndex = users.findIndex(u => u.id === userId);

            if (userIndex !== -1 && users[userIndex].driveTokens) {
                const client = new google.auth.OAuth2(
                    process.env.GOOGLE_CLIENT_ID,
                    process.env.GOOGLE_CLIENT_SECRET,
                    process.env.GOOGLE_DRIVE_REDIRECT_URI
                );

                // Decrypt tokens before revoking
                const rawTokens = isEncrypted(users[userIndex].driveTokens)
                    ? decryptData(users[userIndex].driveTokens)
                    : users[userIndex].driveTokens;

                try {
                    await client.revokeToken(rawTokens.access_token);
                } catch (e) {
                    console.warn('[OAuth] Token revocation failed (might already be invalid):', e.message);
                }

                delete users[userIndex].driveTokens;
                delete users[userIndex].driveFolders;

                fs.writeFile(usersFile, JSON.stringify(users, null, 2), (err) => {
                    if (err) console.error('Error removing drive metadata');

                    req.session.tokens = null;
                    req.session.driveFolders = null;

                    res.send(`
                        <script>
                            alert('Google Drive disconnected successfully.');
                            window.location.href = '/pink-pcos-companion-ui.html';
                        </script>
                    `);
                });
            } else {
                res.status(400).send('Drive not connected.');
            }
        });
    } catch (error) {
        console.error('Revoke Error:', error);
        res.status(500).send('Failed to revoke access');
    }
});

async function getDriveService(userId) {
    return new Promise((resolve, reject) => {
        fs.readFile(usersFile, 'utf8', async (err, data) => {
            if (err) return reject(new Error('Failed to read user data'));
            const users = JSON.parse(data);
            const user = users.find(u => u.id === userId);

            if (!user || !user.driveTokens) {
                return reject(new Error('Google Drive not connected for this user'));
            }

            // Decrypt driveTokens if they are stored encrypted
            const rawTokens = isEncrypted(user.driveTokens)
                ? decryptData(user.driveTokens)
                : user.driveTokens;

            const client = new google.auth.OAuth2(
                process.env.GOOGLE_CLIENT_ID,
                process.env.GOOGLE_CLIENT_SECRET,
                process.env.GOOGLE_DRIVE_REDIRECT_URI
            );

            client.setCredentials(rawTokens);

            // Handle token refresh if necessary
            client.on('tokens', (newTokens) => {
                const refreshed = { ...rawTokens, ...newTokens };
                if (newTokens.refresh_token) {
                    console.log('[OAuth] New refresh token received');
                    refreshed.refresh_token = newTokens.refresh_token;
                }
                // Store refreshed tokens encrypted
                user.driveTokens = encryptData(refreshed);

                // Persist updated (encrypted) tokens
                fs.writeFile(usersFile, JSON.stringify(users, null, 2), (err) => {
                    if (err) console.error('Error auto-updating tokens');
                });
            });

            const drive = google.drive({ version: 'v3', auth: client });

            // Auto-initialize folders if missing
            let folderIds = user.driveFolders;
            logDebug(`[getDriveService] UserID: ${userId}, folderIds in metadata: ${JSON.stringify(folderIds)}`);

            if (!folderIds || Object.keys(folderIds).length < 3) {
                logDebug('[Drive] Folders missing or incomplete for user, initializing...');
                folderIds = await initializeVaultFolders(client);
                user.driveFolders = folderIds;
                fs.writeFile(usersFile, JSON.stringify(users, null, 2), (err) => {
                    if (err) logDebug('Error persisting auto-initialized folders');
                });
            }

            resolve({ drive, folderIds });
        });
    });
}

app.use(express.static('./')); // Serve static files from current directory
app.use('/uploads', express.static(path.join(__dirname, 'uploads'))); // Serve uploads directory

// --- Encryption Helpers ---

function encryptBuffer(buffer) {
    // 1. Generate random per-file key
    const fileKey = crypto.randomBytes(32);
    const fileIv = crypto.randomBytes(12);

    // 2. Encrypt file buffer with AES-256-GCM
    const cipher = crypto.createCipheriv(ALGORITHM, fileKey, fileIv);
    const ciphertext = Buffer.concat([cipher.update(buffer), cipher.final()]);
    const fileAuthTag = cipher.getAuthTag();

    // 3. Encrypt fileKey with MASTER_KEY
    const keyIv = crypto.randomBytes(12);
    const keyCipher = crypto.createCipheriv(ALGORITHM, MASTER_KEY, keyIv);
    const encryptedFileKey = Buffer.concat([keyCipher.update(fileKey), keyCipher.final()]);
    const keyAuthTag = keyCipher.getAuthTag();

    return {
        ciphertext: ciphertext.toString('hex'),
        file_iv: fileIv.toString('hex'),
        file_auth_tag: fileAuthTag.toString('hex'),
        encrypted_file_key: encryptedFileKey.toString('hex'),
        key_iv: keyIv.toString('hex'),
        key_auth_tag: keyAuthTag.toString('hex')
    };
}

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

    // 2. Decrypt file buffer with fileKey
    const decipher = crypto.createDecipheriv(ALGORITHM, fileKey, Buffer.from(file_iv, 'hex'));
    decipher.setAuthTag(Buffer.from(file_auth_tag, 'hex'));
    const decrypted = Buffer.concat([
        decipher.update(Buffer.from(ciphertext, 'hex')),
        decipher.final()
    ]);

    return decrypted;
}

// --- Generic Data Encryption (for strings/objects) ---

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

function decryptData(encryptedObj) {
    if (!encryptedObj || !encryptedObj.content || !encryptedObj.iv || !encryptedObj.tag) {
        return encryptedObj; // Return as is if not an encrypted object
    }

    try {
        const decipher = crypto.createDecipheriv(ALGORITHM, MASTER_KEY, Buffer.from(encryptedObj.iv, 'hex'));
        decipher.setAuthTag(Buffer.from(encryptedObj.tag, 'hex'));
        const decrypted = Buffer.concat([
            decipher.update(Buffer.from(encryptedObj.content, 'hex')),
            decipher.final()
        ]);
        const text = decrypted.toString('utf8');
        return encryptedObj.isObject ? JSON.parse(text) : text;
    } catch (e) {
        console.error('Decryption failed:', e.message);
        return null;
    }
}

// Checks if a value is already an encrypted envelope { content, iv, tag }
function isEncrypted(value) {
    return value && typeof value === 'object' && value.content && value.iv && value.tag;
}

// Helper to decrypt a user object for display/logic
function processUserForDisplay(user) {
    if (!user) return null;
    const displayUser = { ...user };
    const fieldsToDecrypt = ['name', 'email', 'phone', 'age', 'height', 'weight', 'bloodGroup', 'address', 'profilePic'];

    fieldsToDecrypt.forEach(field => {
        if (displayUser[field] && typeof displayUser[field] === 'object' && displayUser[field].content) {
            displayUser[field] = decryptData(displayUser[field]);
        }
    });

    // Decrypt vault items
    if (displayUser.vault && Array.isArray(displayUser.vault)) {
        displayUser.vault = displayUser.vault.map(item => ({
            ...item,
            name: (item.name && typeof item.name === 'object' && item.name.content) ? decryptData(item.name) : item.name,
            date: (item.date && typeof item.date === 'object' && item.date.content) ? decryptData(item.date) : item.date
        }));
    }

    // Decrypt chats if they exist
    if (displayUser.chats && Array.isArray(displayUser.chats)) {
        displayUser.chats = displayUser.chats.map(chat => decryptData(chat));
    }

    return displayUser;
}

// --- Google OAuth2 Setup ---

// Client for Google Drive access
const driveClient = new google.auth.OAuth2(
    process.env.GOOGLE_CLIENT_ID,
    process.env.GOOGLE_CLIENT_SECRET,
    process.env.GOOGLE_DRIVE_REDIRECT_URI
);

const DRIVE_SCOPE = ['https://www.googleapis.com/auth/drive.file'];

// Client for Google Login
const loginOAuth2Client = new google.auth.OAuth2(
    process.env.GOOGLE_CLIENT_ID,
    process.env.GOOGLE_CLIENT_SECRET,
    process.env.GOOGLE_LOGIN_REDIRECT_URI || 'http://localhost:3000/auth/google/callback'
);

const LOGIN_SCOPE = ['email', 'profile'];

// Ensure uploads directory exists
const uploadDir = path.join(__dirname, 'uploads');
if (!fs.existsSync(uploadDir)) {
    fs.mkdirSync(uploadDir);
}

// Ensure passwords file exists
const passwordsFile = path.join(__dirname, 'passwords.json');
if (!fs.existsSync(passwordsFile)) {
    fs.writeFileSync(passwordsFile, JSON.stringify([]));
}

// Ensure users file exists
const usersFile = path.join(__dirname, 'users.json');
if (!fs.existsSync(usersFile)) {
    fs.writeFileSync(usersFile, JSON.stringify([]));
}

// Ensure reset tokens file exists
const resetTokensFile = path.join(__dirname, 'reset_tokens.json');
if (!fs.existsSync(resetTokensFile)) {
    fs.writeFileSync(resetTokensFile, JSON.stringify([]));
}

// Multer Setup for File Uploads
const storage = multer.diskStorage({
    destination: (req, file, cb) => {
        cb(null, 'uploads/');
    },
    filename: (req, file, cb) => {
        // Generate unique filename: timestamp-originalName (or custom name)
        let customName = req.body.customFilename;
        if (customName) {
            // Sanitize: allow only alphanumeric, underscores, and dashes
            customName = customName.replace(/[^a-z0-9\-_]/gi, '_');
            cb(null, customName + path.extname(file.originalname));
        } else {
            const uniqueSuffix = Date.now() + '-' + Math.round(Math.random() * 1E9);
            cb(null, uniqueSuffix + '-' + file.originalname);
        }
    }
});

const upload = multer({ storage: storage });
const memoryStorage = multer.memoryStorage();
const uploadMem = multer({ storage: memoryStorage });

// --- Secure File View (Drive -> Decrypt -> Stream) ---

app.get('/files/:id/view', async (req, res) => {
    const itemId = parseInt(req.params.id);
    const userId = req.session.userId || req.query.userId;

    console.log(`[View] Request for item ${itemId} from user ${userId} (session: ${req.session.userId}, query: ${req.query.userId})`);

    if (!userId) {
        return res.status(401).send('Unauthorized. Please log in.');
    }

    try {
        const { drive } = await getDriveService(userId);

        // 1. Find item metadata in users.json
        const data = await fs.promises.readFile(usersFile, 'utf8');
        const users = JSON.parse(data);
        const targetUser = users.find(u => u.id === userId);

        if (!targetUser) {
            console.error(`[View] User ${userId} not found`);
            return res.status(404).send('User not found');
        }

        const item = (targetUser.vault || []).find(v => v.id === itemId);

        if (!item || !item.drive_file_id) {
            console.error(`[View] Item ${itemId} not found in vault for user ${userId}`);
            return res.status(404).send('Document not found or access denied');
        }

        console.log(`[View] Downloading file ${item.drive_file_id} from Drive...`);

        // 2. Download from Drive
        const driveRes = await drive.files.get(
            { fileId: item.drive_file_id, alt: 'media' },
            { responseType: 'arraybuffer' }
        );

        console.log(`[View] Decrypting file ${item.name}...`);

        // 3. Decrypt
        const decrypted = decryptBuffer({
            ciphertext: Buffer.from(driveRes.data).toString('hex'),
            file_iv: item.file_iv,
            file_auth_tag: item.file_auth_tag,
            encrypted_file_key: item.encrypted_file_key,
            key_iv: item.key_iv,
            key_auth_tag: item.key_auth_tag
        });

        // 4. Stream back to client
        res.setHeader('Content-Type', item.mime_type || 'application/octet-stream');
        res.setHeader('Content-Disposition', `inline; filename="${item.name}"`);
        res.send(decrypted);

    } catch (error) {
        console.error('Secure View Error:', error);
        res.status(500).send('Failed to retrieve or decrypt document: ' + error.message);
    }
});

// Secure File Download (Drive -> Decrypt -> Attachment)
app.get('/files/:id/download', async (req, res) => {
    const itemId = parseInt(req.params.id);
    const userId = req.session.userId || req.query.userId;

    console.log(`[Download] Request for item ${itemId} from user ${userId} (session: ${req.session.userId}, query: ${req.query.userId})`);

    if (!userId) {
        return res.status(401).send('Unauthorized. Please log in.');
    }

    try {
        const { drive } = await getDriveService(userId);

        const data = await fs.promises.readFile(usersFile, 'utf8');
        const users = JSON.parse(data);
        const targetUser = users.find(u => u.id === userId);

        if (!targetUser) {
            console.error(`[Download] User ${userId} not found`);
            return res.status(404).send('User not found');
        }

        const item = (targetUser.vault || []).find(v => v.id === itemId);

        if (!item || !item.drive_file_id) {
            console.error(`[Download] Item ${itemId} not found in vault for user ${userId}`);
            return res.status(404).send('Document not found or access denied');
        }

        console.log(`[Download] Downloading file ${item.drive_file_id} from Drive...`);

        const driveRes = await drive.files.get(
            { fileId: item.drive_file_id, alt: 'media' },
            { responseType: 'arraybuffer' }
        );

        console.log(`[Download] Decrypting file ${item.name}...`);

        const decrypted = decryptBuffer({
            ciphertext: Buffer.from(driveRes.data).toString('hex'),
            file_iv: item.file_iv,
            file_auth_tag: item.file_auth_tag,
            encrypted_file_key: item.encrypted_file_key,
            key_iv: item.key_iv,
            key_auth_tag: item.key_auth_tag
        });

        // Force browser download with the original filename
        const filename = typeof item.name === 'string' ? item.name : 'download';
        res.setHeader('Content-Type', item.mime_type || 'application/octet-stream');
        res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
        res.send(decrypted);

    } catch (error) {
        console.error('Secure Download Error:', error);
        res.status(500).send('Failed to download document: ' + error.message);
    }
});


app.post('/files/upload', uploadMem.single('file'), async (req, res) => {
    const { userId, type } = req.body;
    const sessionUserId = req.session.userId;
    const file = req.file;

    if (!file || !userId || !type) {
        return res.status(400).json({ error: 'Missing file, userId, or type' });
    }

    // Security check: ensure the upload belongs to the logged-in user
    if (userId !== sessionUserId) {
        return res.status(403).json({ error: 'Access denied: User ID mismatch' });
    }

    try {
        const { drive, folderIds } = await getDriveService(userId);

        // 1. Encrypt Buffer
        const encrypted = encryptBuffer(file.buffer);

        // 2. Identify Target Folder
        const typeKey = type.toLowerCase().trim();
        // Try singular, plural, and variations - Fixed precedence with parentheses
        const folderId = folderIds[typeKey] ||
            folderIds[typeKey + 's'] ||
            folderIds[typeKey.replace(/s$/, '')] ||
            (typeKey.includes('presc') ? folderIds['prescriptions'] :
                typeKey.includes('rep') ? folderIds['reports'] : null);

        logDebug(`[Drive] Upload Attempt - User: ${userId}, Type: ${type}, Resolved Key: ${typeKey}, FolderID: ${folderId}`);

        if (!folderId) {
            logDebug(`[Drive] Lookup Failed. Available Folder IDs: ${JSON.stringify(folderIds)}`);
            throw new Error(`Target folder for type "${type}" not initialized or found in metadata.`);
        }

        // 3. Upload Encrypted Blob to Drive using a Readable stream
        const bufferStream = stream.Readable.from(Buffer.from(encrypted.ciphertext, 'hex'));

        const media = {
            mimeType: 'application/octet-stream',
            body: bufferStream
        };

        const driveRes = await drive.files.create({
            requestBody: {
                name: `${Date.now()}_encrypted.bin`,
                parents: [folderId]
            },
            media: media,
            fields: 'id'
        });

        const driveFileId = driveRes.data.id;

        // 4. Store Metadata in users.json
        fs.readFile(usersFile, 'utf8', (err, data) => {
            if (err) return res.status(500).json({ error: 'Storage error' });
            let users = JSON.parse(data);
            const userIndex = users.findIndex(u => u.id === userId);
            if (userIndex === -1) return res.status(404).json({ error: 'User not found' });

            if (!users[userIndex].vault) users[userIndex].vault = [];

            const newItem = {
                id: Date.now(),
                type: type.charAt(0).toUpperCase() + type.slice(1).toLowerCase(),
                name: file.originalname,
                date: new Date().toLocaleDateString('en-GB').replace(/\//g, '-'),
                drive_file_id: driveFileId,
                encrypted_file_key: encrypted.encrypted_file_key,
                file_iv: encrypted.file_iv,
                file_auth_tag: encrypted.file_auth_tag,
                key_iv: encrypted.key_iv,
                key_auth_tag: encrypted.key_auth_tag,
                mime_type: file.mimetype,
                createdAt: new Date().toISOString()
            };

            users[userIndex].vault.push(newItem);

            fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
                if (writeErr) return res.status(500).json({ error: 'Failed to save metadata' });
                res.json({ message: 'Encrypted file uploaded to Drive', itemId: newItem.id });
            });
        });

    } catch (error) {
        logDebug(`Secure Upload Error: ${error.message} - ${error.stack}`);
        res.status(500).json({ error: `Upload process failed: ${error.message}` });
    }
});

// Routes

// 1. File Upload Route (Images & PDFs)
app.post('/upload', upload.single('file'), (req, res) => {
    if (!req.file) {
        return res.status(400).json({ error: 'No file uploaded' });
    }

    // Construct file URL (for frontend display if needed)
    // Assuming server is running on localhost:3000
    const fileUrl = `http://localhost:${PORT}/uploads/${req.file.filename}`;

    res.json({
        message: 'File uploaded successfully',
        filename: req.file.filename,
        path: req.file.path,
        url: fileUrl
    });
});

// 2. Auth Routes

// Initiate Google Login (Consent is implicit since frontend routes through terms.html)
app.get('/auth/google', (req, res) => {
    req.session.pendingConsent = true; // Set consent automatically
    const url = loginOAuth2Client.generateAuthUrl({
        access_type: 'offline',
        scope: LOGIN_SCOPE,
        prompt: 'consent'
    });
    res.redirect(url);
});

// Google Login Callback
app.get('/auth/google/callback', async (req, res) => {
    const { code } = req.query;

    if (!code) {
        return res.status(400).send('Authentication failed: No code provided.');
    }

    try {
        const { tokens } = await loginOAuth2Client.getToken(code);
        loginOAuth2Client.setCredentials(tokens);

        // Fetch user profile from Google
        const oauth2 = google.oauth2({
            auth: loginOAuth2Client,
            version: 'v2'
        });

        const userInfo = await oauth2.userinfo.get();
        const { email, name: googleName, id: googleId } = userInfo.data;

        if (!email) {
            return res.status(400).send('Google account must have an email attached.');
        }

        fs.readFile(usersFile, 'utf8', (err, data) => {
            if (err) return res.status(500).send('Server error loading users.');

            let users = [];
            try { users = JSON.parse(data); } catch (e) { users = []; }

            // 1. Check user by google_id
            let userIndex = users.findIndex(u => u.google_id === googleId);
            
            // 2. Fallback: Check matching by decrypted email
            if (userIndex === -1) {
                userIndex = users.findIndex(u => {
                    const decEmail = isEncrypted(u.email) ? decryptData(u.email) : u.email;
                    return decEmail && decEmail.toLowerCase() === email.toLowerCase();
                });
            }

            const finalizeLogin = (loggedInUser) => {
                req.session.userId = loggedInUser.id;
                req.session.pendingConsent = false; // Reset session consent
                res.redirect('/pink-pcos-companion-ui.html');
            };

            if (userIndex !== -1) {
                // User found. Step 3: link google_id if missing
                if (!users[userIndex].google_id) {
                    users[userIndex].google_id = googleId;
                }
                
                // Apply stored consent if available
                if (req.session.pendingConsent) {
                    users[userIndex].consent_given = true;
                    users[userIndex].consent_timestamp = new Date().toISOString();
                }

                fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
                    if (writeErr) console.error('Failed to update linked user');
                    finalizeLogin(users[userIndex]);
                });
            } else {
                // 4. Create new user
                const newUser = {
                    id: crypto.randomUUID(),
                    google_id: googleId,
                    email: encryptData(email),
                    name: encryptData(googleName || 'Google User'),
                    password_hash: null,
                    auth_provider: 'google',
                    consent_given: !!req.session.pendingConsent,
                    consent_timestamp: req.session.pendingConsent ? new Date().toISOString() : null,
                    drive_connected: false,
                    created_at: new Date().toISOString(),
                    vault: [],
                    chats: []
                };

                users.push(newUser);
                fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
                    if (writeErr) {
                        console.error('Failed to create user:', writeErr);
                        return res.status(500).send('Failed to create account.');
                    }
                    finalizeLogin(newUser);
                });
            }
        });
    } catch (error) {
        console.error('Google Auth Error:', error);
        res.status(500).send('Authentication failed: ' + error.message);
    }
});

// Local Email Registration
app.post('/auth/register', async (req, res) => {
    const { email, password, name, consent } = req.body;

    if (!email || !password || !name) {
        return res.status(400).json({ error: 'All fields are required.' });
    }
    if (password.length < 8) {
        return res.status(400).json({ error: 'Password must be at least 8 characters long.' });
    }
    if (!consent) {
        return res.status(403).json({ error: 'Please accept the Terms & Conditions.' });
    }

    fs.readFile(usersFile, 'utf8', async (err, data) => {
        if (err) return res.status(500).json({ error: 'Database error.' });
        
        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }

        // Check if email already exists
        const existingUser = users.find(u => {
            const decEmail = isEncrypted(u.email) ? decryptData(u.email) : u.email;
            return decEmail && decEmail.toLowerCase() === email.toLowerCase();
        });

        if (existingUser) {
            return res.status(409).json({ error: 'An account with this email already exists.' });
        }

        try {
            const password_hash = await bcrypt.hash(password, 10);
            
            const newUser = {
                id: crypto.randomUUID(),
                google_id: null,
                email: encryptData(email),
                name: encryptData(name),
                password_hash: password_hash,
                auth_provider: 'local',
                consent_given: true,
                consent_timestamp: new Date().toISOString(),
                drive_connected: false,
                created_at: new Date().toISOString(),
                vault: [],
                chats: []
            };

            users.push(newUser);
            fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
                if (writeErr) return res.status(500).json({ error: 'Failed to save account.' });
                
                req.session.userId = newUser.id;
                res.json({ message: 'Registration successful', userId: newUser.id });
            });
        } catch (hashError) {
            console.error('Password hashing error:', hashError);
            res.status(500).json({ error: 'Registration failed due to server error.' });
        }
    });
});

// Local Email Login
app.post('/auth/login', (req, res) => {
    const { email, password, consent } = req.body;

    if (!email || !password) {
        return res.status(400).json({ error: 'Email and password are required.' });
    }
    if (!consent) {
        return res.status(403).json({ error: 'Please accept the Terms & Conditions.' });
    }

    fs.readFile(usersFile, 'utf8', async (err, data) => {
        if (err) return res.status(500).json({ error: 'Database error.' });
        
        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }

        const userIndex = users.findIndex(u => {
            const decEmail = isEncrypted(u.email) ? decryptData(u.email) : u.email;
            return decEmail && decEmail.toLowerCase() === email.toLowerCase();
        });

        if (userIndex === -1) {
            return res.status(401).json({ error: 'Invalid email or password.' });
        }

        const user = users[userIndex];

        if (!user.password_hash) {
            return res.status(401).json({ error: 'This account was created with Google. Please use Continue with Google.' });
        }

        const match = await bcrypt.compare(password, user.password_hash);
        if (!match) {
            return res.status(401).json({ error: 'Invalid email or password.' });
        }

        // Apply consent if missing (for legacy users)
        if (!user.consent_given) {
            user.consent_given = true;
            user.consent_timestamp = new Date().toISOString();
            
            fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
                if(writeErr) console.error('Error auto-updating consent on login:', writeErr);
            });
        }

        req.session.userId = user.id;
        res.json({ message: 'Login successful', userId: user.id });
    });
});

// --- Symptom Tracking Routes ---

// 1. Save Symptoms (Encrypted)
app.post('/symptoms/save', async (req, res) => {
    const { userId, symptoms } = req.body;

    if (!userId || !symptoms) {
        return res.status(400).json({ error: 'Missing userId or symptoms' });
    }

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Storage error' });
        let users = JSON.parse(data);
        const userIndex = users.findIndex(u => u.id === userId);
        if (userIndex === -1) return res.status(404).json({ error: 'User not found' });

        if (!users[userIndex].symptoms) users[userIndex].symptoms = [];

        // Encrypt symptoms data using existing AES-256-GCM helper
        const encryptedSymptoms = encryptData(symptoms);
        
        users[userIndex].symptoms.push({
            id: Date.now(),
            data: encryptedSymptoms,
            createdAt: new Date().toISOString()
        });

        fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
            if (writeErr) return res.status(500).json({ error: 'Failed to save symptoms' });
            res.json({ message: 'Symptoms saved securely' });
        });
    });
});

// 2. Get Latest Symptoms (Decrypted)
app.get('/symptoms/latest/:userId', (req, res) => {
    const userId = req.params.userId;
    if (!userId) return res.status(401).json({ error: 'Unauthorized' });

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Storage error' });
        const users = JSON.parse(data);
        const user = users.find(u => u.id === userId);
        
        if (!user || !user.symptoms || user.symptoms.length === 0) {
            return res.json({ symptoms: null });
        }

        // Get the most recent entry
        const latestEntry = user.symptoms[user.symptoms.length - 1];
        try {
            // Decrypt using existing AES-256-GCM helper
            const decryptedSymptoms = decryptData(latestEntry.data);
            res.json({ 
                symptoms: decryptedSymptoms, 
                timestamp: latestEntry.createdAt 
            });
        } catch (e) {
            console.error('Failed to decrypt symptoms:', e);
            res.status(500).json({ error: 'Decryption failed' });
        }
    });
});

// 3. Get Symptom History (Decrypted)
app.get('/symptoms/history/:userId', (req, res) => {
    const userId = req.params.userId;
    if (!userId) return res.status(401).json({ error: 'Unauthorized' });

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Storage error' });
        const users = JSON.parse(data);
        const user = users.find(u => u.id === userId);
        
        if (!user || !user.symptoms || user.symptoms.length === 0) {
            return res.json({ history: [] });
        }

        try {
            // Decrypt all entries and format them for the dashboard
            const history = user.symptoms.map(entry => {
                const decryptedSymptoms = decryptData(entry.data);
                const d = new Date(entry.createdAt);
                const dateStr = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
                
                return {
                    date: dateStr,
                    pain: parseInt(decryptedSymptoms.menstrual?.pain) || 0,
                    fatigue: parseInt(decryptedSymptoms.metabolic?.fatigue) || 0,
                    anxiety: parseInt(decryptedSymptoms.emotional?.anxiety) || 0,
                    mood: decryptedSymptoms.emotional?.mood || 'neutral',
                    raw: decryptedSymptoms // Keep raw data just in case
                };
            });
            
            // Return only the last 14 entries
            const recentHistory = history.slice(-14);
            res.json({ history: recentHistory });
        } catch (e) {
            console.error('Failed to decrypt symptom history:', e);
            res.status(500).json({ error: 'Decryption failed' });
        }
    });
});

// Logout
app.post('/logout', (req, res) => {
    req.session.destroy((err) => {
        if (err) {
            console.error('Logout error:', err);
            return res.status(500).json({ error: 'Failed to logout' });
        }
        res.clearCookie('connect.sid');
        res.json({ message: 'Logged out successfully' });
    });
});

// Check Auth Status
app.get('/auth/status', (req, res) => {
    if (!req.session.userId) {
        return res.status(401).json({ error: 'Not logged in' });
    }
    
    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });

        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }

        const user = users.find(u => u.id === req.session.userId);
        if (!user) return res.status(401).json({ error: 'User not found' });
        
        const decryptedName = decryptData(user.name);
        res.json({ userId: user.id, name: decryptedName });
    });
});

// Profile Routes

// Get Profile
app.get('/profile/:id', (req, res) => {
    const userId = req.params.id;

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });

        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }

        const user = users.find(u => u.id === userId);

        if (!user) {
            return res.status(404).json({ error: 'User not found' });
        }

        const displayUser = processUserForDisplay(user);
        const { password, driveTokens, ...userData } = displayUser;
        res.json(userData);
    });
});

// Update Profile
app.post('/update-profile', (req, res) => {
    const { id, name, email, phone, age, height, weight, bloodGroup, address, profilePic } = req.body;

    if (!id) {
        return res.status(400).json({ error: 'User ID is required' });
    }

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });

        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }

        const userIndex = users.findIndex(u => u.id === id);

        if (userIndex === -1) {
            return res.status(404).json({ error: 'User not found' });
        }

        // Update user fields with encryption
        users[userIndex] = {
            ...users[userIndex],
            name: name ? encryptData(name) : users[userIndex].name,
            email: email ? encryptData(email) : users[userIndex].email,
            phone: phone ? encryptData(phone) : users[userIndex].phone,
            age: age ? encryptData(age) : users[userIndex].age,
            height: height ? encryptData(height) : users[userIndex].height,
            weight: weight ? encryptData(weight) : users[userIndex].weight,
            bloodGroup: bloodGroup ? encryptData(bloodGroup) : users[userIndex].bloodGroup,
            address: address ? encryptData(address) : users[userIndex].address,
            profilePic: profilePic ? encryptData(profilePic) : users[userIndex].profilePic
        };

        fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
            if (writeErr) return res.status(500).json({ error: 'Failed to update profile' });
            res.json({ message: 'Profile updated successfully', user: processUserForDisplay(users[userIndex]) });
        });
    });
});


// --- Chat History ---

app.post('/chat/save', (req, res) => {
    const { userId, message, sender } = req.body;

    if (!userId || !message || !sender) {
        return res.status(400).json({ error: 'User ID, message, and sender are required' });
    }

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });

        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }

        const userIndex = users.findIndex(u => u.id === userId);
        if (userIndex === -1) return res.status(404).json({ error: 'User not found' });

        if (!users[userIndex].chats) users[userIndex].chats = [];

        const chatEntry = encryptData({
            message,
            sender, // 'user' or 'bot'
            timestamp: new Date().toISOString()
        });

        users[userIndex].chats.push(chatEntry);

        fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
            if (writeErr) return res.status(500).json({ error: 'Failed to save chat' });
            res.json({ message: 'Chat saved' });
        });
    });
});

app.get('/chat/history/:userId', (req, res) => {
    const { userId } = req.params;

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });

        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }

        const user = users.find(u => u.id === userId);
        if (!user) return res.status(404).json({ error: 'User not found' });

        const chats = (user.chats || []).map(chat => decryptData(chat));
        res.json(chats);
    });
});

// --- Vault Routes ---

// Get User's Vault Items
app.get('/vault/:userId', (req, res) => {
    const userId = req.params.userId;
    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });
        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }
        const user = users.find(u => u.id === userId);
        if (!user) return res.status(404).json({ error: 'User not found' });

        const displayUser = processUserForDisplay(user);
        res.json(displayUser.vault || []);
    });
});

// Save Vault Item (Report/Prescription)
app.post('/save-vault', (req, res) => {
    const { userId, type, name, date, fileUrl } = req.body;

    if (!userId || !type || !name || !date || !fileUrl) {
        return res.status(400).json({ error: 'All fields are required' });
    }

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });
        let users = [];
        try { users = JSON.parse(data); } catch (e) { users = []; }
        const userIndex = users.findIndex(u => u.id === userId);
        if (userIndex === -1) return res.status(404).json({ error: 'User not found' });

        if (!users[userIndex].vault) users[userIndex].vault = [];

        const newItem = {
            id: Date.now(),
            type,
            name: encryptData(name),
            date: encryptData(date),
            fileUrl,
            createdAt: new Date().toISOString()
        };

        users[userIndex].vault.push(newItem);

        fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
            if (writeErr) return res.status(500).json({ error: 'Failed to save vault item' });
            res.json({ message: 'Item saved to vault successfully', item: newItem });
        });
    });
});

// Delete Vault Item
app.post('/delete-vault', async (req, res) => {
    const { userId, itemId } = req.body;

    if (!userId || !itemId) {
        return res.status(400).json({ error: 'UserID and ItemID are required' });
    }

    fs.readFile(usersFile, 'utf8', async (err, data) => {
        if (err) return res.status(500).json({ error: 'Server error' });
        let users = JSON.parse(data);
        const userIndex = users.findIndex(u => u.id === userId);
        if (userIndex === -1) return res.status(404).json({ error: 'User not found' });

        const vault = users[userIndex].vault || [];
        const itemIndex = vault.findIndex(item => item.id === parseInt(itemId));

        if (itemIndex === -1) {
            return res.status(404).json({ error: 'Item not found in vault' });
        }

        const item = vault[itemIndex];

        try {
            // 1. Delete from Google Drive if drive_file_id exists
            if (item.drive_file_id) {
                try {
                    const { drive } = await getDriveService(userId);
                    await drive.files.delete({ fileId: item.drive_file_id });
                    logDebug(`[Drive] Deleted file ${item.drive_file_id} for user ${userId}`);
                } catch (driveErr) {
                    logDebug(`[Drive] Deletion failed for file ${item.drive_file_id}: ${driveErr.message}. Proceeding with local cleanup.`);
                }
            }

            // 2. Delete from local /uploads if fileUrl exists (legacy uploads)
            if (item.fileUrl) {
                try {
                    const filename = path.basename(item.fileUrl);
                    const localPath = path.join(__dirname, 'uploads', filename);
                    if (fs.existsSync(localPath)) {
                        fs.unlinkSync(localPath);
                        logDebug(`[Local] Deleted physical file: ${localPath}`);
                    }
                } catch (localErr) {
                    logDebug(`[Local] Deletion failed for ${item.fileUrl}: ${localErr.message}`);
                }
            }

            // 3. Update users.json
            users[userIndex].vault.splice(itemIndex, 1);

            fs.writeFile(usersFile, JSON.stringify(users, null, 2), (writeErr) => {
                if (writeErr) return res.status(500).json({ error: 'Failed to update database' });
                res.json({ message: 'Item deleted from website, drive, and backend' });
            });

        } catch (error) {
            logDebug(`Delete Vault Error: ${error.message}`);
            res.status(500).json({ error: 'An error occurred during deletion: ' + error.message });
        }
    });
});

// --- Forgot Password System ---

const transporter = nodemailer.createTransport({
    host: process.env.SMTP_HOST || 'smtp.ethereal.email',
    port: process.env.SMTP_PORT || 587,
    secure: process.env.SMTP_SECURE === 'true', // true for 465, false for other ports
    auth: {
        user: process.env.SMTP_USER,
        pass: process.env.SMTP_PASS
    }
});

console.log(`[SMTP] Initialized with host: ${process.env.SMTP_HOST || 'ethereal (mock)'}`);
if (!process.env.SMTP_USER || !process.env.SMTP_PASS) {
    console.warn('[SMTP] WARNING: SMTP_USER or SMTP_PASS is missing in .env. Emails will fail to send.');
}

app.post('/auth/forgot-password', async (req, res) => {
    const { email } = req.body;
    if (!email) return res.status(400).json({ error: 'Email is required' });

    // Always return success for security
    const successMsg = { message: 'If an account exists, an email has been sent.' };

    fs.readFile(usersFile, 'utf8', (err, data) => {
        if (err) return res.json(successMsg);
        const users = JSON.parse(data);

        let foundUser = null;
        for (const u of users) {
            const decryptedEmail = decryptData(u.email);
            if (decryptedEmail === email) {
                foundUser = u;
                break;
            }
        }

        if (foundUser) {
            const token = crypto.randomBytes(32).toString('hex');
            const expires = Date.now() + 15 * 60 * 1000; // 15 mins

            fs.readFile(resetTokensFile, 'utf8', (err, tData) => {
                let tokens = JSON.parse(tData || '[]');
                tokens.push({
                    userId: foundUser.id,
                    token,
                    status: 'PENDING',
                    expires
                });
                fs.writeFile(resetTokensFile, JSON.stringify(tokens, null, 2), () => { });

                // Construct approval links
                const approveUrl = `http://localhost:${PORT}/reset/approve?token=${token}`;
                const denyUrl = `http://localhost:${PORT}/reset/deny?token=${token}`;

                console.log(`\n--- [FORGOT PASSWORD EMAIL MOCK] ---`);
                console.log(`To: ${email}`);
                console.log(`Approve Link: ${approveUrl}`);
                console.log(`Deny Link: ${denyUrl}`);
                console.log(`Expires in 15 minutes.\n-----------------------------------\n`);

                // Attempt to send (will likely fail with placeholders, but mock is in logs)
                transporter.sendMail({
                    from: '"Secure Vault" <vault@example.com>',
                    to: email,
                    subject: "Password Reset Approval Required",
                    html: `<p>A password reset was requested for your account.</p>
                           <p><a href="${approveUrl}"><b>Approve Request</b></a></p>
                           <p><a href="${denyUrl}"><b>Deny & Block Request</b></a></p>
                           <p>This request expires in 15 minutes.</p>`
                }).catch(e => console.warn('[Email] Failed to send actual email (using mock logs):', e.message));
            });
        }
        res.json(successMsg);
    });
});

app.get('/reset/approve', (req, res) => {
    let { token } = req.query;
    if (token) token = token.trim();

    console.log(`\n[Reset-Approve] --- ATTEMPT ---`);
    console.log(`[Reset-Approve] Token from URL: "${token}"`);

    try {
        if (!fs.existsSync(resetTokensFile)) fs.writeFileSync(resetTokensFile, '[]');
        const data = fs.readFileSync(resetTokensFile, 'utf8');
        let tokens = JSON.parse(data || '[]');
        const now = Date.now();

        const idx = tokens.findIndex(t => t.token === token);
        if (idx === -1) {
            console.error(`[Reset-Approve] Error: Token not found in database.`);
            return res.status(400).send('Invalid or unrecognized reset token.');
        }

        const t = tokens[idx];
        console.log(`[Reset-Approve] Found token entry: Status=${t.status}, Expires=${t.expires}, Now=${now}`);

        if (now > t.expires) {
            console.error(`[Reset-Approve] Error: Token has expired.`);
            return res.status(400).send('This reset link has expired.');
        }

        if (t.status !== 'PENDING' && t.status !== 'APPROVED') {
            console.error(`[Reset-Approve] Error: Token state is ${t.status}`);
            return res.status(400).send(`This request has already been ${t.status.toLowerCase()}.`);
        }

        if (t.status === 'PENDING') {
            t.status = 'APPROVED';
            fs.writeFileSync(resetTokensFile, JSON.stringify(tokens, null, 2));
            console.log(`[Reset-Approve] Success: Token status updated to APPROVED.`);
        } else {
            console.log(`[Reset-Approve] Token was already APPROVED.`);
        }

        console.log(`[Reset-Approve] Redirecting user to reset-password.html`);
        res.redirect(`/reset-password.html?token=${token}`);

    } catch (err) {
        console.error(`[Reset-Approve] Critical Exception:`, err);
        res.status(500).send('Internal server error during approval.');
    }
});

app.get('/reset/deny', (req, res) => {
    const { token } = req.query;
    fs.readFile(resetTokensFile, 'utf8', (err, data) => {
        let tokens = JSON.parse(data || '[]');
        const idx = tokens.findIndex(t => t.token === token);

        if (idx !== -1) {
            tokens[idx].status = 'DENIED';
            fs.writeFile(resetTokensFile, JSON.stringify(tokens, null, 2), () => {
                res.send('Password reset request has been blocked and invalidated.');
            });
        } else {
            res.status(400).send('Invalid token.');
        }
    });
});

app.post('/reset-password', async (req, res) => {
    let { token, newPassword } = req.body;
    if (token) token = token.trim();

    console.log(`\n[Reset-Password] --- ATTEMPT ---`);
    console.log(`[Reset-Password] Token: "${token}"`);

    if (!token || !newPassword) {
        return res.status(400).json({ error: 'Token and new password required' });
    }

    try {
        if (!fs.existsSync(resetTokensFile)) return res.status(403).json({ error: 'No tokens found' });

        const tData = fs.readFileSync(resetTokensFile, 'utf8');
        let tokens = JSON.parse(tData || '[]');
        const now = Date.now();

        const tIdx = tokens.findIndex(t => t.token === token);
        if (tIdx === -1) {
            console.error(`[Reset-Password] Error: Token not found in database.`);
            return res.status(403).json({ error: 'Access denied: Invalid token' });
        }

        const t = tokens[tIdx];
        console.log(`[Reset-Password] Entry: status=${t.status}, expires=${t.expires}, now=${now}`);

        if (t.status !== 'APPROVED') {
            console.error(`[Reset-Password] Error: Token status is ${t.status}, must be APPROVED.`);
            return res.status(403).json({ error: 'Access denied: Request not approved via email.' });
        }

        if (now > t.expires) {
            console.error(`[Reset-Password] Error: Token expired.`);
            return res.status(403).json({ error: 'Access denied: Token expired.' });
        }

        const userId = t.userId;
        const uData = fs.readFileSync(usersFile, 'utf8');
        let users = JSON.parse(uData || '[]');
        const uIdx = users.findIndex(u => u.id === userId);

        if (uIdx !== -1) {
            users[uIdx].password = await bcrypt.hash(newPassword, 10);

            // Invalidate token
            tokens.splice(tIdx, 1);

            fs.writeFileSync(usersFile, JSON.stringify(users, null, 2));
            fs.writeFileSync(resetTokensFile, JSON.stringify(tokens, null, 2));

            console.log(`[Reset-Password] Success: Password reset for user ${userId}. Token removed.`);
            res.json({ message: 'Password updated successfully. You can now log in.' });
        } else {
            console.error(`[Reset-Password] Error: User ${userId} not found.`);
            res.status(404).json({ error: 'User not found' });
        }

    } catch (err) {
        console.error(`[Reset-Password] Critical Exception:`, err);
        res.status(500).json({ error: 'Internal server error during reset.' });
    }
});

// --- Folder Logic ---

async function initializeVaultFolders(auth) {
    const drive = google.drive({ version: 'v3', auth });

    // 1. Check for "Vault" folder
    let vaultFolderId;
    const listRes = await drive.files.list({
        q: "name = 'Vault' and mimeType = 'application/vnd.google-apps.folder' and trashed = false",
        fields: 'files(id, name)',
        spaces: 'drive'
    });

    if (listRes.data.files.length > 0) {
        vaultFolderId = listRes.data.files[0].id;
    } else {
        const createRes = await drive.files.create({
            resource: { name: 'Vault', mimeType: 'application/vnd.google-apps.folder' },
            fields: 'id'
        });
        vaultFolderId = createRes.data.id;
    }

    // 2. Check for subfolders
    const subfolders = ['Prescriptions', 'Reports'];
    const folderIds = { vault: vaultFolderId };

    for (const name of subfolders) {
        const res = await drive.files.list({
            q: `name = '${name}' and '${vaultFolderId}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false`,
            fields: 'files(id, name)'
        });

        if (res.data.files.length > 0) {
            folderIds[name.toLowerCase()] = res.data.files[0].id;
        } else {
            const createSub = await drive.files.create({
                resource: {
                    name,
                    mimeType: 'application/vnd.google-apps.folder',
                    parents: [vaultFolderId]
                },
                fields: 'id'
            });
            folderIds[name.toLowerCase()] = createSub.data.id;
        }
    }

    return folderIds;
}

// ===== GROQ AI ROUTES =====

const GROQ_API_KEY = process.env.GROQ_API_KEY;
const GROQ_API_URL = 'https://api.groq.com/openai/v1/chat/completions';
const GROQ_MODEL = 'llama-3.3-70b-versatile';

async function callGroq(messages) {
    const https = require('https');
    const body = JSON.stringify({
        model: GROQ_MODEL,
        messages,
        temperature: 0.1,
        max_tokens: 2048
    });

    return new Promise((resolve, reject) => {
        const url = new URL(GROQ_API_URL);
        const options = {
            hostname: url.hostname,
            path: url.pathname,
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${GROQ_API_KEY}`,
                'Content-Length': Buffer.byteLength(body)
            }
        };

        const req = https.request(options, (res) => {
            let data = '';
            res.on('data', (chunk) => data += chunk);
            res.on('end', () => {
                try {
                    const parsed = JSON.parse(data);
                    if (parsed.error) return reject(new Error(parsed.error.message || 'Groq API error'));
                    resolve(parsed.choices[0].message.content);
                } catch (e) {
                    reject(new Error('Failed to parse Groq response'));
                }
            });
        });

        req.on('error', reject);
        req.write(body);
        req.end();
    });
}

// --- 1. Chatbot: Ask Anything ---
app.post('/ai/chat', async (req, res) => {
    const { message, userId } = req.body;
    if (!message) return res.status(400).json({ error: 'Message is required' });

    try {
        let chatHistory = [];

        // Load last 10 chat messages for context
        if (userId) {
            try {
                const data = fs.readFileSync(usersFile, 'utf8');
                const users = JSON.parse(data);
                const user = users.find(u => u.id === userId);
                if (user && user.chats) {
                    const recent = (user.chats || []).slice(-10).map(c => decryptData(c)).filter(Boolean);
                    chatHistory = recent.map(c => ({
                        role: c.sender === 'user' ? 'user' : 'assistant',
                        content: c.message
                    }));
                }
            } catch (e) {
                console.warn('[Groq/chat] Could not load history:', e.message);
            }
        }

        const messages = [
            {
                role: 'system',
                content: `You are HerCare+, a compassionate and knowledgeable PCOS (Polycystic Ovary Syndrome) health companion. You specialize in helping women understand and manage PCOS symptoms, treatments, diet, hormonal health, and emotional wellbeing. Always be empathetic, supportive, and concise. Provide evidence-based information but always remind users to consult a healthcare professional for medical decisions. Keep responses under 200 words unless a detailed explanation is specifically requested. 

STRICT FORMATTING RULE: When listing symptoms, advice, or steps, ALWAYS use bullet points (using '*') and ensure each point starts on a NEW LINE. Avoid long blocks of text.`
            },
            ...chatHistory,
            { role: 'user', content: message }
        ];

        const reply = await callGroq(messages);
        res.json({ reply });
    } catch (error) {
        console.error('[Groq/chat] Error:', error.message);
        res.status(500).json({ error: 'AI service unavailable. Please try again.' });
    }
});

// --- 2. Meal Planner: Generate PCOS-Friendly Recipes ---
app.post('/ai/meal-plan', async (req, res) => {
    const { ingredients } = req.body;
    if (!ingredients || !ingredients.trim()) {
        return res.status(400).json({ error: 'Ingredients are required' });
    }

    try {
        const messages = [
            {
                role: 'system',
                content: `You are a certified PCOS nutritionist and Master Chef. Your goal is to generate PCOS-friendly recipes that are clinically sound and easy to follow with professional detail.

CRITICAL QUANTITY RULES (FAILURE TO FOLLOW IS UNACCEPTABLE):
1. IF USER SAYS "Rice, Egg" (no quantities): Assume exactly ONE PERSON portion. You MUST include precise quantities in the ingredients list (e.g., "1/2 cup Brown Rice", "2 large Eggs").
2. IF USER SAYS "500g Chicken" (with quantities): Use that EXACT amount.
3. ALL ingredients MUST have a quantity (grams, cups, tbsp, etc.). Never list just "Rice".
4. Calories and Protein MUST be calculated based on the total ingredients used.

CRITICAL INSTRUCTION RULES (FAILURE TO FOLLOW IS UNACCEPTABLE):
1. Every step MUST include the flame/heat level (e.g., "Heat a pan on medium-high flame", "Simmer on low heat").
2. Every step MUST include timing (e.g., "Sauté for 4-5 minutes until the onions are golden brown").
3. Steps must be highly detailed and sequential.
4. Example step: "Next, add the diced tomatoes to the pan and stir-fry on medium flame for exactly 3 minutes until they turn soft and pulpy."

STRICT OUTPUT FORMAT — respond ONLY with valid JSON, no extra text:
{
  "recipes": [
    {
      "name": "Recipe Name",
      "description": "Benefit for PCOS patients",
      "calories": 420,
      "protein": "28g",
      "glycemic_index": "Low (42)",
      "prep_time": "25 mins",
      "ingredients": ["1/2 cup Brown Rice", "2 large Eggs", "1 tbsp Coconut Oil"],
      "steps": [
        "First, heat 1 tbsp coconut oil in a non-stick pan on medium flame for 1 minute.",
        "Next, crack 2 eggs into the pan and scramble on medium heat for 2 minutes until fully cooked.",
        "Then, add the pre-cooked 1/2 cup brown rice and toss on high flame for 3 minutes, adding salt to taste."
      ],
      "pcos_benefits": "Helps manage insulin levels due to fiber and protein."
    }
  ]
}

PCOS Nutritional Standards:
- Low GI (< 55)
- High Protein/Fiber
- Anti-inflammatory
- NO refined sugar`
            },
            {
                role: 'user',
                content: `I have these ingredients: ${ingredients}\n\nPlease generate 2 PCOS-friendly recipes for me.`
            }
        ];

        const reply = await callGroq(messages);

        // Parse JSON from response
        let parsed;
        try {
            // Extract JSON even if model wraps it in markdown
            const jsonMatch = reply.match(/\{[\s\S]*\}/);
            if (!jsonMatch) throw new Error('No JSON found');
            parsed = JSON.parse(jsonMatch[0]);
        } catch (e) {
            console.warn('[Groq/meal] JSON parse failed, returning raw:', e.message);
            return res.json({ raw: reply });
        }

        res.json(parsed);
    } catch (error) {
        console.error('[Groq/meal] Error:', error.message);
        res.status(500).json({ error: 'AI service unavailable. Please try again.' });
    }
});

// --- 3. Test Results: No-Report PCOS Assessment ---
app.post('/ai/test-assessment', async (req, res) => {
    const { cycleInfo, flowInfo, diet, hairGrowth } = req.body;
    if (!cycleInfo || !flowInfo || !diet || !hairGrowth) {
        return res.status(400).json({ error: 'All fields are required' });
    }

    try {
        const messages = [
            {
                role: 'system',
                content: `You are a compassionate gynecological health assistant specializing in PCOS assessment. Based on user-reported symptoms, provide a clear, empathetic health assessment.

STRICT OUTPUT FORMAT — respond ONLY with valid JSON, no extra text:
{
  "risk_level": "low" | "moderate" | "high",
  "risk_emoji": "✅" | "⚠️" | "🔴",
  "headline": "Short headline about their status",
  "summary": "2-3 sentence overall summary",
  "insights": [
    {
      "icon": "🔴" | "⚠️" | "✅",
      "title": "Insight title",
      "text": "Detailed explanation with clinical context (2-3 sentences)"
    }
  ],
  "recommendation": "Clear next step recommendation (1-2 sentences)",
  "disclaimer": "Always include: This is not medical advice — always consult a qualified healthcare professional."
}

Analyze each symptom with clinical knowledge about PCOS. Be supportive and never alarmist.`
            },
            {
                role: 'user',
                content: `Please assess my PCOS risk based on these symptoms:

1. Cycle information: ${cycleInfo}
2. Menstrual flow: ${flowInfo}  
3. Diet habits (junk food frequency): ${diet}
4. Unusual facial/body hair: ${hairGrowth}

Please provide an honest, compassionate assessment.`
            }
        ];

        const reply = await callGroq(messages);

        let parsed;
        try {
            const jsonMatch = reply.match(/\{[\s\S]*\}/);
            if (!jsonMatch) throw new Error('No JSON found');
            parsed = JSON.parse(jsonMatch[0]);
        } catch (e) {
            console.warn('[Groq/assessment] JSON parse failed:', e.message);
            return res.json({ raw: reply });
        }

        res.json(parsed);
    } catch (error) {
        console.error('[Groq/assessment] Error:', error.message);
        res.status(500).json({ error: 'AI service unavailable. Please try again.' });
    }
});

// Start Server
app.listen(PORT, () => {
    console.log(`[Gateway] Server running on http://localhost:${PORT}`);
});

/* 
  NOTE: Auto-starting Zmodel internally is disabled. 
  Services are now centrally managed by the root app.py for better stability.
*/

