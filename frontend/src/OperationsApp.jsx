import React, { useState } from 'react';
import { OperationsLayout } from './layout/OperationsLayout';
import { UserManagement } from './views/admin/UserManagement';
import { LicenseManagement } from './views/admin/LicenseManagement';
import { ModelManagement } from './views/system/ModelManagement';
import { ToastProvider } from './components/Toast';

function OperationsApp() {
  const [currentView, setCurrentView] = useState('users');

  const views = {
    users: <UserManagement />,
    licenses: <LicenseManagement />,
    models: <ModelManagement />
  };

  return (
    <ToastProvider>
      <OperationsLayout 
        currentView={currentView} 
        setCurrentView={setCurrentView}
      >
        {views[currentView]}
      </OperationsLayout>
    </ToastProvider>
  );
}

export default OperationsApp;
