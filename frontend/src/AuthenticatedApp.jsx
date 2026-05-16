import React, { useState, useEffect } from 'react';
import { MainLayout } from './layout/MainLayout';
import { DashboardView } from './views/DashboardView';
import { EditorView } from './views/EditorView';
import { CharactersView } from './views/CharactersView';
import { WorldbuildingView } from './views/WorldbuildingView';
import { StatisticsView } from './views/StatisticsView';
import { AuthorStyleLibrary } from './views/AuthorStyleLibrary';
import { InspirationLibrary } from './views/InspirationLibrary';
import { SystemConfigLayout } from './views/SystemConfigLayout';
import { HelpGuideView } from './views/HelpGuideView';
import { ToastProvider } from './components/Toast';
import { AgentWritingView } from './views/agent/AgentWritingView';
import { OutlineManagementView } from './views/OutlineManagementView';
import { CoolPointView } from './views/CoolPointView';
import { ResearcherView } from './views/ResearcherView';
import { NovelWorkflowView } from './views/NovelWorkflowView';
import api from './lib/api';

function AuthenticatedApp() {
  const [currentView, setCurrentView] = useState('dashboard');
  const [novels, setNovels] = useState([]);
  const [selectedNovel, setSelectedNovel] = useState(null);
  const [navigationState, setNavigationState] = useState(null);
  const [workflowViewMounted, setWorkflowViewMounted] = useState(false);

  useEffect(() => {
    fetchNovels();
  }, []);

  useEffect(() => {
    if (novels.length > 0 && !selectedNovel) {
      setSelectedNovel(novels[0]);
    } else if (novels.length > 0 && selectedNovel) {
       const updated = novels.find(n => n.id === selectedNovel.id);
       if (updated) {
           setSelectedNovel(updated);
       } else {
           // Selected novel no longer exists (e.g. deleted), switch to first
           setSelectedNovel(novels[0]);
       }
    } else if (novels.length === 0) {
        setSelectedNovel(null);
    }
  }, [novels]);

  const fetchNovels = async () => {
    try {
      const response = await api.get('/novels/');
      setNovels(response.data);
    } catch (error) {
      console.error('Failed to fetch novels:', error);
    }
  };

  useEffect(() => {
    fetchNovels();
  }, [currentView]); // Re-fetch when view changes to update list after agent creation

  useEffect(() => {
    if (currentView === 'novel-workflow') {
      setWorkflowViewMounted(true);
    }
  }, [currentView]);

  const handleNavigation = (item) => {
    if (item.novel_id) {
        const targetNovel = novels.find(n => n.id === item.novel_id);
        if (targetNovel) {
            setSelectedNovel(targetNovel);
        }
    }
    
    // Set navigation state for views to consume
    setNavigationState(item);

    // Switch View
    if (item.type === 'novel' || item.type === 'chapter') {
        setCurrentView('editor');
    } else if (item.type === 'character') {
        setCurrentView('characters');
    }
  };

  const views = {
    dashboard: <DashboardView
                  novels={novels}
                  selectedNovel={selectedNovel}
                  setSelectedNovel={setSelectedNovel}
                  fetchNovels={fetchNovels}
                />,
    editor: <EditorView
              novels={novels}
              selectedNovel={selectedNovel}
              setSelectedNovel={setSelectedNovel}
              navigationState={navigationState}
              fetchNovels={fetchNovels}
            />,
    'agent-writing': <AgentWritingView
              novels={novels}
              selectedNovel={selectedNovel}
              setSelectedNovel={setSelectedNovel}
              fetchNovels={fetchNovels}
            />,
    'novel-workflow': <NovelWorkflowView
              novels={novels}
              selectedNovel={selectedNovel}
              setSelectedNovel={setSelectedNovel}
              fetchNovels={fetchNovels}
            />,
    characters: <CharactersView
                  novels={novels}
                  selectedNovel={selectedNovel}
                  setSelectedNovel={setSelectedNovel}
                />,
    'outline-management': <OutlineManagementView
              novels={novels}
              selectedNovel={selectedNovel}
              setSelectedNovel={setSelectedNovel}
            />,
    'cool-points': <CoolPointView
              novels={novels}
              selectedNovel={selectedNovel}
              setSelectedNovel={setSelectedNovel}
            />,
    'researcher': <ResearcherView
              novels={novels}
              selectedNovel={selectedNovel}
              setSelectedNovel={setSelectedNovel}
            />,
    'author-styles': <AuthorStyleLibrary />,
    inspiration: <InspirationLibrary novels={novels} />,
    worldbuilding: <WorldbuildingView
                      selectedNovel={selectedNovel}
                      novels={novels}
                      setSelectedNovel={setSelectedNovel}
                   />,
    statistics: <StatisticsView
                  novels={novels}
                  selectedNovel={selectedNovel}
                  setSelectedNovel={setSelectedNovel}
                />,
    system: <SystemConfigLayout />,
    help: <HelpGuideView />
  };

  return (
    <ToastProvider>
      <MainLayout 
        currentView={currentView} 
        setCurrentView={setCurrentView}
        onNavigate={handleNavigation}
      >
        {currentView !== 'novel-workflow' ? views[currentView] : null}
        {(workflowViewMounted || currentView === 'novel-workflow') ? (
          <div className={currentView === 'novel-workflow' ? 'h-full' : 'hidden'}>
            {views['novel-workflow']}
          </div>
        ) : null}
      </MainLayout>
    </ToastProvider>
  );
}

export default AuthenticatedApp;
