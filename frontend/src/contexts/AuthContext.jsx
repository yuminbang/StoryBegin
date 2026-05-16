import { createContext, useContext, useState, useEffect } from 'react';
import { authApi, desktopApi } from '../lib/api';
import JSEncrypt from 'jsencrypt';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(null);
    const [token, setToken] = useState(localStorage.getItem('token'));
    const [loading, setLoading] = useState(true);
    const [isLicenseActive, setIsLicenseActive] = useState(false);

    const isDesktop = window.electron?.isDesktop;

    useEffect(() => {
        const fetchUser = async () => {
            if (isDesktop) {
                // Desktop Mode Logic
                try {
                    const statusRes = await desktopApi.getStatus();
                    if (statusRes.data.is_active) {
                        setIsLicenseActive(true);
                        // In desktop mode, we auto-login as a "Desktop User"
                        // We can fetch the dummy user from backend or just mock it here
                        // Since backend get_current_user returns a dummy user, calling authApi.me() should work IF we skip token check
                        // BUT, authApi.me() sends Bearer token. 
                        // Let's try calling authApi.me() anyway. The interceptor sends token if exists.
                        // If we don't have token, we send nothing. Backend should handle it if IS_DESKTOP.
                        
                        try {
                             const userRes = await authApi.me();
                             setUser(userRes.data);
                        } catch (e) {
                             // If me() fails (maybe backend strictness), just set a mock user
                             console.warn("Failed to fetch desktop user, using mock", e);
                             setUser({ username: "Desktop User", is_superuser: true, is_staff: true });
                        }
                    } else {
                        setIsLicenseActive(false);
                        setUser(null);
                    }
                } catch (error) {
                    console.error("Failed to check license status", error);
                    setIsLicenseActive(false);
                    setUser(null);
                }
            } else {
                // Web Mode Logic
                if (token) {
                    try {
                        const response = await authApi.me();
                        setUser(response.data);
                    } catch (error) {
                        console.error("Failed to fetch user", error);
                        localStorage.removeItem('token');
                        setToken(null);
                        setUser(null);
                    }
                }
            }
            setLoading(false);
        };
        fetchUser();
    }, [token, isDesktop]);

    const login = async (username, password) => {
        if (isDesktop) return; // Disable login in desktop
        // ... existing login logic ...
        // Fetch public key
        let encryptedPassword = password;
        try {
            const keyResponse = await authApi.getPublicKey();
            const publicKey = keyResponse.data.public_key;
            
            if (publicKey) {
                const encryptor = new JSEncrypt();
                encryptor.setPublicKey(publicKey);
                const encrypted = encryptor.encrypt(password);
                if (encrypted) {
                    encryptedPassword = encrypted;
                }
            }
        } catch (error) {
            console.error("Failed to fetch public key or encrypt password", error);
            // Fallback to plain password if encryption fails (though backend might reject it if configured strictly)
        }

        const formData = new URLSearchParams();
        formData.append('username', username);
        formData.append('password', encryptedPassword);
        
        const response = await authApi.login(formData);
        const { access_token } = response.data;
        
        localStorage.setItem('token', access_token);
        setToken(access_token);
        
        // Fetch user immediately to ensure state is updated before navigation
        try {
            // Temporarily set loading to true while we fetch user
            setLoading(true);
            // We need to manually set the header for this request since the interceptor 
            // might read the old token from localStorage if we didn't just set it, 
            // but we did set it. However, state updates (setToken) are async? 
            // No, localStorage is sync. Interceptor reads from localStorage.
            // So authApi.me() should work.
            const userResponse = await authApi.me();
            setUser(userResponse.data);
        } catch (error) {
            console.error("Failed to fetch user after login", error);
            localStorage.removeItem('token');
            setToken(null);
            throw error;
        } finally {
            setLoading(false);
        }
    };

    const register = async (data) => {
        if (isDesktop) return;
        await authApi.register(data);
    };

    const logout = () => {
        if (isDesktop) return; // Cannot logout in desktop
        localStorage.removeItem('token');
        setToken(null);
        setUser(null);
    };

    return (
        <AuthContext.Provider value={{ 
            user, 
            loading, 
            login, 
            register, 
            logout, 
            isAuthenticated: !!user, 
            isAdmin: user?.is_superuser || user?.is_staff,
            isDesktop,
            isLicenseActive
        }}>
            {children}
        </AuthContext.Provider>
    );
};

export const useAuth = () => useContext(AuthContext);
