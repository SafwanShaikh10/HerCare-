const express = require('express');
const cors = require('cors');
const bodyParser = require('body-parser');
const crypto = require('crypto');
const twilio = require('twilio');
const fs = require('fs');
const path = require('path');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(cors());
app.use(bodyParser.json());
app.use(express.static(path.join(__dirname)));

// Encryption Config
const ALGORITHM = 'aes-256-gcm';
const SECRET_KEY = process.env.ENCRYPTION_KEY || 'v-7h_8j!kL2mNp5rStUuWwXyZ1a2b3c4';

// Helper: Encrypt Data
function encryptData(text) {
  if (!text) return null;
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv(ALGORITHM, Buffer.from(SECRET_KEY), iv);
  let encrypted = cipher.update(text, 'utf8', 'hex');
  encrypted += cipher.final('hex');
  const tag = cipher.getAuthTag().toString('hex');
  return { content: encrypted, iv: iv.toString('hex'), tag: tag };
}

// Helper: Decrypt Data
function decryptData(encryptedObj) {
  if (!encryptedObj || !encryptedObj.content) return null;
  const decipher = crypto.createDecipheriv(ALGORITHM, Buffer.from(SECRET_KEY), Buffer.from(encryptedObj.iv, 'hex'));
  decipher.setAuthTag(Buffer.from(encryptedObj.tag, 'hex'));
  let decrypted = decipher.update(encryptedObj.content, 'hex', 'utf8');
  decrypted += decipher.final('utf8');
  return decrypted;
}

// Data Store
const DATA_FILE = path.join(__dirname, 'users.json');
function getUsers() { return fs.existsSync(DATA_FILE) ? JSON.parse(fs.readFileSync(DATA_FILE, 'utf8')) : {}; }
function saveUsers(users) { fs.writeFileSync(DATA_FILE, JSON.stringify(users, null, 2)); }

// Routes

// Get Profile
app.get('/support-profile/:userId', (req, res) => {
  const { userId } = req.params;
  const users = getUsers();
  const user = users[userId];
  if (!user || !user.support_profile) return res.status(404).json({ error: 'Not found' });

  const contacts = user.support_profile.contacts.map(c => ({
    id: c.id,
    name: decryptData(c.name),
    phone: decryptData(c.phone),
    role: decryptData(c.role)
  }));

  res.json({ success: true, contacts });
});

// Save Profile
app.post('/support-profile/save', (req, res) => {
  const { userId, contacts } = req.body;
  const users = getUsers();
  
  const encryptedContacts = contacts.map(c => ({
    id: c.id,
    name: encryptData(c.name),
    phone: encryptData(c.phone),
    role: encryptData(c.role)
  }));

  users[userId] = { support_profile: { contacts: encryptedContacts } };
  saveUsers(users);
  res.json({ success: true });
});

// Trigger SMS Alert
app.post('/period/start', async (req, res) => {
  const { userId, customMessage, senderName } = req.body;
  const users = getUsers();
  const user = users[userId];

  if (!user || !user.support_profile) return res.status(400).json({ error: 'No profile' });

  const finalSenderName = senderName || 'A user';
  const results = [];
  for (const contact of user.support_profile.contacts) {
    const contactName = decryptData(contact.name);
    const phone = decryptData(contact.phone);
    
    // Format message: {Contact person Name}, you’ve got a message from {sender_name}: "{message}" — HerCare+
    const formattedMessage = `${contactName}, you’ve got a message from ${finalSenderName}:\n\n"${customMessage}"\n\n— HerCare+`;
    
    try {
      await sendSMS(phone, formattedMessage);
      results.push({ contact: contactName, status: 'success' });
    } catch (err) {
      results.push({ contact: contactName, status: 'failed', error: err.message });
    }
  }

  res.json({ success: true, results });
});

// Twilio SMS Provider
async function sendSMS(to, body) {
  const cleanPhone = to.trim().startsWith('+') ? to.trim() : `+${to.trim().replace(/\D/g, '')}`;
  if (!process.env.TWILIO_SID || process.env.TWILIO_TOKEN.includes('your_')) {
    console.log(`[SIMULATION] SMS to ${cleanPhone}: ${body}`);
    return;
  }
  const client = twilio(process.env.TWILIO_SID, process.env.TWILIO_TOKEN);
  await client.messages.create({ body, from: process.env.TWILIO_PHONE, to: cleanPhone });
}

app.listen(PORT, () => console.log(`Server running on http://localhost:${PORT}`));
