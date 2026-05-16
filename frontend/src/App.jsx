import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import Login from './views/Login';
import ProductIntro from './views/ProductIntro';
import LicenseActivation from './views/LicenseActivation';
import AuthenticatedApp from './AuthenticatedApp';
import OperationsApp from './OperationsApp';

const PrivateRoute = ({ children }) => {
    const { isAuthenticated, loading, isDesktop, isLicenseActive } = useAuth();
    if (loading) return <div className="flex justify-center items-center h-screen">Loading...</div>;
    
    if (isDesktop && !isLicenseActive) {
        return <Navigate to="/activate" />;
    }
    
    return isAuthenticated ? children : <Navigate to="/login" />;
};

const AdminRoute = ({ children }) => {
    const { isAuthenticated, loading, isAdmin, isDesktop } = useAuth();
    if (loading) return <div className="flex justify-center items-center h-screen">Loading...</div>;
    
    // Disable Ops in Desktop Mode
    if (isDesktop) return <Navigate to="/" />;

    if (!isAuthenticated) return <Navigate to="/login" />;
    return isAdmin ? children : <Navigate to="/" />;
};

function AppRoutes() {
    const { isDesktop } = useAuth();

    return (
        <Routes>
            <Route path="/product-intro" element={<ProductIntro />} />
            <Route path="/login" element={isDesktop ? <Navigate to="/" /> : <Login />} />
            <Route path="/activate" element={<LicenseActivation />} />
            <Route path="/ops/*" element={
                <AdminRoute>
                    <OperationsApp />
                </AdminRoute>
            } />
            <Route path="/*" element={
                <PrivateRoute>
                    <AuthenticatedApp />
                </PrivateRoute>
            } />
        </Routes>
    );
}

export default function App() {
    return (
        <Router>
            <AuthProvider>
                <AppRoutes />
            </AuthProvider>
        </Router>
    );
}
