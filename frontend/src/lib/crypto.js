import CryptoJS from 'crypto-js';
import JSEncrypt from 'jsencrypt';
import { authApi } from './api';

let publicKey = null;

export const getPublicKey = async () => {
    if (publicKey) return publicKey;
    try {
        const response = await authApi.getPublicKey();
        publicKey = response.data.public_key;
        return publicKey;
    } catch (error) {
        console.error("Failed to fetch public key", error);
        return null;
    }
};

// Generate a random 32-byte (256-bit) AES key
export const generateAESKey = () => {
    // Generate random bytes
    const key = CryptoJS.lib.WordArray.random(32);
    return key;
};

// Encrypt the AES key with RSA Public Key
export const encryptAESKey = (aesKey, serverPublicKey) => {
    const encryptor = new JSEncrypt();
    encryptor.setPublicKey(serverPublicKey);
    // Convert AES key to Base64 string for transmission inside RSA
    const keyBase64 = CryptoJS.enc.Base64.stringify(aesKey);
    return encryptor.encrypt(keyBase64);
};

// Encrypt data with AES Key
export const encryptData = (data, aesKey) => {
    const jsonStr = JSON.stringify(data);
    const iv = CryptoJS.lib.WordArray.random(16);
    
    const encrypted = CryptoJS.AES.encrypt(jsonStr, aesKey, {
        iv: iv,
        mode: CryptoJS.mode.CBC,
        padding: CryptoJS.pad.Pkcs7
    });
    
    // Combine IV and Ciphertext
    const combined = iv.concat(encrypted.ciphertext);
    return CryptoJS.enc.Base64.stringify(combined);
};

// Decrypt data with AES Key
export const decryptData = (encryptedBase64, aesKey) => {
    const encryptedData = CryptoJS.enc.Base64.parse(encryptedBase64);
    
    // Extract IV (first 16 bytes = 4 words)
    const iv = CryptoJS.lib.WordArray.create(encryptedData.words.slice(0, 4), 16);
    
    // Extract Ciphertext (rest)
    // Note: sigBytes is the number of significant bytes
    const ciphertext = CryptoJS.lib.WordArray.create(
        encryptedData.words.slice(4), 
        encryptedData.sigBytes - 16
    );
    
    const decrypted = CryptoJS.AES.decrypt(
        { ciphertext: ciphertext },
        aesKey,
        {
            iv: iv,
            mode: CryptoJS.mode.CBC,
            padding: CryptoJS.pad.Pkcs7
        }
    );
    
    const decryptedStr = decrypted.toString(CryptoJS.enc.Utf8);
    return JSON.parse(decryptedStr);
};
