import React, { useState } from 'react';
import { desktopApi } from '../lib/api';
import { useNavigate } from 'react-router-dom';

export default function LicenseActivation() {
    const [licenseKey, setLicenseKey] = useState('');
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(false);
    const navigate = useNavigate();

    const handleActivate = async (e) => {
        e.preventDefault();
        setError('');
        setLoading(true);

        try {
            const response = await desktopApi.activate(licenseKey);
            if (response.data.is_active) {
                // Reload window to re-check status in AuthContext
                window.location.reload();
            } else {
                setError(response.data.message || 'Activation failed');
            }
        } catch (err) {
            console.error(err);
            let msg = 'Activation failed. Please check your license key.';
            if (err.response) {
                // Server responded with a status code other than 2xx
                msg = err.response.data?.detail || msg;
            } else if (err.request) {
                // Request was made but no response received
                msg = 'Network Error: Unable to reach the activation server. Please ensure the backend service is running.';
            } else {
                // Something happened in setting up the request
                msg = err.message || msg;
            }
            setError(msg);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center bg-gray-50 py-12 px-4 sm:px-6 lg:px-8">
            <div className="max-w-md w-full space-y-8">
                <div>
                    <h2 className="mt-6 text-center text-3xl font-extrabold text-gray-900">
                        Activate StoryBegin
                    </h2>
                    <p className="mt-2 text-center text-sm text-gray-600">
                        Please enter your license key to activate the product.
                    </p>
                </div>
                <form className="mt-8 space-y-6" onSubmit={handleActivate}>
                    <div className="rounded-md shadow-sm -space-y-px">
                        <div>
                            <label htmlFor="license-key" className="sr-only">License Key</label>
                            <textarea
                                id="license-key"
                                name="license-key"
                                required
                                className="appearance-none rounded-none relative block w-full px-3 py-2 border border-gray-300 placeholder-gray-500 text-gray-900 rounded-t-md rounded-b-md focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 focus:z-10 sm:text-sm"
                                placeholder="Paste your license key here..."
                                value={licenseKey}
                                onChange={(e) => setLicenseKey(e.target.value)}
                                rows={5}
                            />
                        </div>
                    </div>

                    {error && (
                        <div className="text-red-500 text-sm text-center">
                            {error}
                        </div>
                    )}

                    <div>
                        <button
                            type="submit"
                            disabled={loading}
                            className={`group relative w-full flex justify-center py-2 px-4 border border-transparent text-sm font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 ${loading ? 'opacity-50 cursor-not-allowed' : ''}`}
                        >
                            {loading ? 'Activating...' : 'Activate'}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}
