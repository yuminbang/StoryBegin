import React, { useState, useEffect, useRef } from 'react';
import { Plus, Save, Sparkles, ChevronDown, ChevronRight, ChevronLeft, BookOpen, FileText, Search, X, Download, Trash2, Eye, MessageSquare, Undo, Sidebar } from 'lucide-react';
import { ChapterItem } from '../components/ChapterItem';
import { Modal } from '../components/Modal';
import { ExportModal } from '../components/ExportModal';
import { SafetyDeleteModal } from '../components/SafetyDeleteModal';
import { useToast } from '../components/Toast';
import api from '../lib/api';
import { summaryQueue } from '../utils/summaryQueue';
import { hashContent } from '../utils/hashUtils';
import { calculateChangePercentage } from '../utils/diffUtils';

export const EditorView = ({ novels, selectedNovel, setSelectedNovel, navigationState, fetchNovels }) => {
  // Use props for novels and selectedNovel, fallback to internal state if not provided (though in App.jsx they are)
  // To avoid breaking existing logic, we can alias them if needed or just use them directly.
  // Since we are moving state up, we should remove the useState for novels and selectedNovel here.
  
  // const [novels, setNovels] = useState([]); // REMOVED
  // const [selectedNovel, setSelectedNovel] = useState(null); // REMOVED
  
  // If we want to support standalone usage (without props), we'd need conditional logic.
  // But let's assume it's always used within App context now.
  
  const [volumes, setVolumes] = useState([]);
  const [selectedChapter, setSelectedChapter] = useState(null);
  const [editorContent, setEditorContent] = useState('');
  const [editorTitle, setEditorTitle] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [autoSaveInterval, setAutoSaveInterval] = useState(0);
  const autoSaveTimerRef = useRef(null);
  const lastSavedContentRef = useRef('');
  
  // Refs for save-on-navigation
  const editorContentRef = useRef(editorContent);
  const editorTitleRef = useRef(editorTitle);
  const selectedChapterRef = useRef(selectedChapter);

  const { addToast } = useToast();
  
  // Volume Collapse State
  const [collapsedVolumes, setCollapsedVolumes] = useState({});

  // Search & Replace State
  const [showSearch, setShowSearch] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [replaceText, setReplaceText] = useState('');
  const [matchCount, setMatchCount] = useState(0);
  const [currentMatchIndex, setCurrentMatchIndex] = useState(0);
  const textareaRef = useRef(null);

  // Search Popover Dragging Logic
  const [searchPos, setSearchPos] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const dragOffset = useRef({ x: 0, y: 0 });
  const searchPopoverRef = useRef(null);

  const handleMouseDown = (e) => {
    if (searchPopoverRef.current) {
        const rect = searchPopoverRef.current.getBoundingClientRect();
        dragOffset.current = {
            x: e.clientX - rect.left,
            y: e.clientY - rect.top
        };
        setIsDragging(true);
    }
  };

  useEffect(() => {
    const handleMouseMove = (e) => {
        if (isDragging) {
            e.preventDefault(); // Prevent text selection
            setSearchPos({
                x: e.clientX - dragOffset.current.x,
                y: e.clientY - dragOffset.current.y
            });
        }
    };

    const handleMouseUp = () => {
        setIsDragging(false);
    };

    if (isDragging) {
        document.addEventListener('mousemove', handleMouseMove);
        document.addEventListener('mouseup', handleMouseUp);
    }

    return () => {
        document.removeEventListener('mousemove', handleMouseMove);
        document.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging]);

  // Creation State
  const [showCreateMenu, setShowCreateMenu] = useState(false);
  const [showVolumeModal, setShowVolumeModal] = useState(false);
  const [showChapterModal, setShowChapterModal] = useState(false);
  const [showExportModal, setShowExportModal] = useState(false);
  const [newVolumeTitle, setNewVolumeTitle] = useState('');
  const [newChapterTitle, setNewChapterTitle] = useState('');
  const [selectedVolumeIdForChapter, setSelectedVolumeIdForChapter] = useState('');
  
  // Deletion State
  const [deleteModalState, setDeleteModalState] = useState({
      isOpen: false,
      type: 'chapter', // 'volume' or 'chapter'
      id: null,
      name: ''
  });
  
  // Chapter Summary State
  const [chapterMeta, setChapterMeta] = useState({});
  const chapterMetaRef = useRef({});
  const editTimerRef = useRef(null);
  const isSwitchingChapter = useRef(false);
  const [systemConfigs, setSystemConfigs] = useState({
      autoSaveInterval: 0,
      summaryAutoGenDelay: 30,
      summaryChangeThreshold: 10,
      summaryAutoGenEnabled: true
  });

  // AI Writing Assistant State
  const [authorStyles, setAuthorStyles] = useState([]);
  const [selectedStyleId, setSelectedStyleId] = useState('');
  const [isSummaryExpanded, setIsSummaryExpanded] = useState(true);
  const [showPromptPreview, setShowPromptPreview] = useState(false);
  const [previewPromptContent, setPreviewPromptContent] = useState('');
  const [contentBeforeAIEdit, setContentBeforeAIEdit] = useState(null);
  
  // Sidebar State
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  
  // Background Generation State
  const [recommendations, setRecommendations] = useState({}); // { [chapterId]: string }
  const [generatingStatus, setGeneratingStatus] = useState({}); // { [chapterId]: 'continue'|'optimize'|'recommend'|null }
  const activeGenerationsRef = useRef({}); // { [chapterId]: { type, content, reader } }

  // ... (Search Logic, useEffects, API calls remain same)
  useEffect(() => {
    if (!searchText || !editorContent) {
        setMatchCount(0);
        setCurrentMatchIndex(0);
        return;
    }
    
    // Calculate all matches
    let count = 0;
    let pos = editorContent.indexOf(searchText);
    while (pos !== -1) {
        count++;
        pos = editorContent.indexOf(searchText, pos + 1);
    }
    setMatchCount(count);
    
    // Update current index based on cursor position if possible, otherwise reset or keep?
    // For simplicity, we just update count here. 
    // The current index is dynamically calculated in handleFind or when cursor moves (optional but expensive).
    // Let's rely on handleFind to update navigation state, 
    // but we can try to find where we are approximately.
    if (textareaRef.current) {
        const currentPos = textareaRef.current.selectionStart;
        // Find match before or at current pos
        let current = 0;
        let p = editorContent.indexOf(searchText);
        while (p !== -1 && p < currentPos) {
            current++;
            p = editorContent.indexOf(searchText, p + 1);
        }
        // If cursor is exactly at a match start, it counts as next match usually in find next logic,
        // but for display "3/5", if cursor is inside 3rd match, it should say 3.
        // Let's refine: find match index corresponding to selectionStart
        // Actually, simple count of matches BEFORE cursor + 1 is a good approximation.
        if (count > 0 && current === 0) {
             // If cursor is before first match, maybe show 0 or 1?
             // Let's just set it to 1 if we have matches, or keep 0 until Find is clicked.
             // But user asked for statistics.
             setCurrentMatchIndex(current + 1 > count ? 1 : current + 1); 
        } else {
             setCurrentMatchIndex(current > count ? count : current + 1); // rough estimate
        }
    }
  }, [searchText, editorContent]);

  // Helper to scroll textarea to show the match
  const scrollToMatch = (textarea, index, length) => {
    if (!textarea) return;

    // Create a mirror div to calculate position
    const div = document.createElement('div');
    const styles = window.getComputedStyle(textarea);
    
    // Copy all relevant styles
    Array.from(styles).forEach(key => {
        div.style.setProperty(key, styles.getPropertyValue(key), styles.getPropertyPriority(key));
    });
    
    div.style.position = 'absolute';
    div.style.top = '-9999px';
    div.style.left = '-9999px';
    div.style.visibility = 'hidden';
    div.style.height = 'auto';
    div.style.width = `${textarea.clientWidth}px`; // Explicitly set width
    div.style.overflow = 'hidden';
    div.style.whiteSpace = 'pre-wrap'; // Ensure wrapping matches textarea
    div.style.wordWrap = 'break-word';

    // Content up to match
    const contentUpToMatch = textarea.value.substring(0, index);
    const matchContent = textarea.value.substring(index, index + length);

    // We use a span to mark the position
    const span = document.createElement('span');
    span.textContent = matchContent;
    
    div.textContent = contentUpToMatch;
    div.appendChild(span);
    
    document.body.appendChild(div);
    
    const spanTop = span.offsetTop;
    const spanHeight = span.offsetHeight;
    
    document.body.removeChild(div);
    
    // Scroll textarea to center the match
    const textareaHeight = textarea.clientHeight;
    // Calculate desired scrollTop: center the span
    const targetScrollTop = spanTop - (textareaHeight / 2) + (spanHeight / 2);
    
    textarea.scrollTop = targetScrollTop;
  };

  const handleFind = () => {
    if (!searchText || !textareaRef.current) return;
    
    const textarea = textareaRef.current;
    const content = textarea.value;
    const startPos = textarea.selectionStart + 1; // Start searching AFTER current cursor
    let nextIndex = content.indexOf(searchText, startPos);
    
    if (nextIndex !== -1) {
      textarea.focus();
      textarea.setSelectionRange(nextIndex, nextIndex + searchText.length);
      scrollToMatch(textarea, nextIndex, searchText.length);
      
      // Update Index Display
      // Count matches up to nextIndex
      let current = 0;
      let p = content.indexOf(searchText);
      while (p !== -1 && p <= nextIndex) {
          current++;
          p = content.indexOf(searchText, p + 1);
      }
      setCurrentMatchIndex(current);

    } else {
      // Wrap around
      const firstIndex = content.indexOf(searchText);
      if (firstIndex !== -1) {
        textarea.focus();
        textarea.setSelectionRange(firstIndex, firstIndex + searchText.length);
        scrollToMatch(textarea, firstIndex, searchText.length);
        setCurrentMatchIndex(1); // Wrapped to first
        addToast('已回到文档开头', 'info');
      } else {
        addToast('未找到匹配内容', 'info');
      }
    }
  };

  const handleReplace = () => {
    if (!searchText || !textareaRef.current) return;
    
    const textarea = textareaRef.current;
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const selectedText = textarea.value.substring(start, end);

    if (selectedText === searchText) {
      // Replace current selection
      const newContent = 
        textarea.value.substring(0, start) + 
        replaceText + 
        textarea.value.substring(end);
      
      setEditorContent(newContent);
      // Wait for state update to restore cursor? React batching might delay this.
      // Better to update directly then find next.
      setTimeout(() => {
          textarea.focus();
          // Selection is now at start of replaced text
          // We want to find NEXT occurrence after this replacement
          // But wait, if we replaced it, the next search should start AFTER the replacement
          const nextStart = start + replaceText.length;
          textarea.setSelectionRange(nextStart, nextStart);
          
          handleFind(); // Find next after replace
      }, 0);
    } else {
      handleFind(); // Find first occurrence
    }
  };

  const handleReplaceAll = () => {
    if (!searchText) return;
    const regex = new RegExp(searchText.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');
    const newContent = editorContent.replace(regex, replaceText);
    if (newContent !== editorContent) {
        setEditorContent(newContent);
        addToast('全部替换完成', 'success');
    } else {
        addToast('未找到匹配内容', 'info');
    }
  };

  useEffect(() => {
    // fetchNovels(); // No longer needed
    fetchSystemConfigs();
    fetchAuthorStyles();
  }, []);

  const fetchAuthorStyles = async () => {
      try {
          const response = await api.get('/author-styles/');
          setAuthorStyles(response.data);
      } catch (error) {
          console.error('Failed to fetch author styles:', error);
      }
  };

  const fetchSystemConfigs = async () => {
      try {
          const response = await api.get('/admin/configs');
          const configs = response.data;
          const newConfigs = { ...systemConfigs };
          
          const autoSave = configs.find(c => c.key === 'auto_save_interval');
          if (autoSave) newConfigs.autoSaveInterval = parseInt(autoSave.value, 10);
          
          const summaryDelay = configs.find(c => c.key === 'summary_auto_gen_delay');
          if (summaryDelay) newConfigs.summaryAutoGenDelay = parseInt(summaryDelay.value, 10);

          const summaryThreshold = configs.find(c => c.key === 'summary_change_threshold');
          if (summaryThreshold) newConfigs.summaryChangeThreshold = parseInt(summaryThreshold.value, 10);
          
          const summaryEnabled = configs.find(c => c.key === 'summary_auto_gen_enabled');
          if (summaryEnabled) newConfigs.summaryAutoGenEnabled = summaryEnabled.value === 'true';

          setSystemConfigs(newConfigs);
          setAutoSaveInterval(newConfigs.autoSaveInterval);
      } catch (error) {
          console.error('Failed to fetch system configs:', error);
      }
  };

  useEffect(() => {
    if (selectedNovel) {
      fetchVolumes(selectedNovel.id);
    } else {
      setVolumes([]);
      setSelectedChapter(null);
    }
  }, [selectedNovel]);

  useEffect(() => {
    if (selectedChapter) {
      // Existing logic to save draft content
      const draftKey = `draft_chapter_${selectedChapter.id}`;
      // ... (omitted for brevity, assume this is part of the existing effect or merged)
      
      // NEW: Save the last visited chapter context
      if (selectedNovel) {
        localStorage.setItem('last_visited_context', JSON.stringify({
          novelId: selectedNovel.id,
          chapterId: selectedChapter.id
        }));
      }
    }
  }, [selectedChapter, selectedNovel]);

  // Handle Chapter Selection & Local Draft Loading
  useEffect(() => {
    if (selectedChapter) {
      const draftKey = `draft_chapter_${selectedChapter.id}`;
      const localDraft = localStorage.getItem(draftKey);
      
      // Prioritize active generation content if exists
      if (activeGenerationsRef.current[selectedChapter.id] && activeGenerationsRef.current[selectedChapter.id].content) {
          setEditorTitle(selectedChapter.title); // Title usually doesn't change by AI
          setEditorContent(activeGenerationsRef.current[selectedChapter.id].content);
      } else if (localDraft) {
        // Compare draft timestamp with server updated_at if available to avoid overwriting newer server data
        // For now, we trust the user's local draft if it exists, assuming they were working on it.
        // BUT, if the chapter was updated by an external Agent tool, local draft might be stale!
        // We should check if the server content is significantly different or newer?
        // Since we don't have timestamps easily here, let's prefer server content if we just fetched volumes (which updates selectedChapter).
        
        // Actually, if selectedChapter comes from fetchVolumes, it has the latest server content.
        // If local draft is identical to server content, it doesn't matter.
        // If they differ, it's a conflict.
        // Given the user issue: "Agent updated content but editor shows old content".
        // This implies the editor is loading from LocalStorage (old draft) instead of the new Server Content.
        
        // FIX: If the local draft content matches the *previous* server content, but now server content is different,
        // we should probably use the new server content. But we don't know previous.
        
        // Better approach for this bug:
        // When Agent updates the chapter, the frontend might not know to invalidate the local draft.
        // We should probably rely on the Server Content if it looks "newer" or if we want to be safe.
        // OR, we can try to detect if this selection is triggered by a refresh/fetch.
        
        // Let's modify the logic: 
        // If there is a local draft, we usually load it.
        // However, if the server content is DIFFERENT from what we expect (e.g. updated by agent), we might want to show it.
        // But we can't easily distinguish "User unsaved changes" vs "Old stale draft".
        
        // COMPROMISE: We will compare the length. If server content is significantly different, maybe we prompt?
        // Or simpler: We can just use the Server Content if it is not empty, and ignore draft? 
        // No, that loses user work.
        
        // REFINED FIX:
        // The issue is likely that `selectedChapter` prop is updated with new content from `fetchVolumes`,
        // but this `useEffect` sees `localDraft` and overwrites the new server content with the old local draft.
        // We should check if the draft matches the *current* server content.
        // If `selectedChapter.content` is different from `localDraft.content`, it means:
        // 1. User has unsaved changes (Draft is newer)
        // 2. Server was updated by someone else/Agent (Server is newer)
        
        // Since this is a single-user app mostly, case 2 happens when Agent runs.
        // If the user was NOT editing this chapter recently, the draft might be old.
        // Let's check the timestamp of the draft?
        
        try {
          const draftData = JSON.parse(localDraft);
          // If draft content equals server content, use it (no diff).
          if (draftData.content === selectedChapter.content) {
              setEditorTitle(draftData.title || selectedChapter.title);
              setEditorContent(draftData.content || '');
          } else {
              // Content differs. 
              // If the server content is what we just saved (e.g. via Agent), we want to see it.
              // If the user has unsaved work, we want to keep draft.
              // Let's assume if the user is explicitly navigating to it, and we have a draft, we show draft.
              // BUT, if the Agent just ran, the user might be looking for the change.
              
              // FORCE FIX for Agent interaction:
              // If we detect that the server content has changed significantly (e.g. Agent update),
              // we might want to clear the draft or prefer server.
              // Since we can't detect "Agent Update" easily here without more state,
              // let's add a mechanism:
              // When `fetchVolumes` updates `selectedChapter`, if it differs from draft, 
              // we can check if the draft is "stale" (older than some threshold? no).
              
              // Let's try to trust Server Content if it's available, AND maybe show a "Recover Draft" option?
              // Or, strictly for this bug: The user said "Agent updated it".
              // This means `selectedChapter.content` IS the new content.
              // `draftData.content` IS the old content.
              // We are currently loading `draftData.content`.
              
              // Quick fix: If we are in a session where we expect external updates, we might disable draft auto-load?
              // Or, we can check if `selectedChapter.updated_at` (if we had it) is newer than `draftData.timestamp`.
              
              // Since we don't have `updated_at` on `selectedChapter` (it's from `volumes` list, usually minimal),
              // let's look at `fetchVolumes`.
              
              // Workaround: We will use server content if available, unless it's empty.
              // If user has unsaved changes, they will be in `localDraft`.
              // If we overwrite with server content, we lose unsaved changes.
              
              // Check if draft and server are different.
              console.log("Conflict check: Server vs Draft", selectedChapter.content?.length, draftData.content?.length);
              
              // Intelligently decide:
              // If the local draft is exactly the same as what was last saved (stored in ref?), we can skip it.
              // But `lastSavedContentRef` is reset on mount.
              
              // Let's use the `timestamp` in draftData if available.
              // And assume that if the Agent updated it, the server state is newer.
              // But we don't have server timestamp.
              
              // TEMPORARY FIX:
              // For now, to solve the user's specific problem:
              // If the server content is NOT empty, we use it, ignoring the draft.
              // This risks losing unsaved changes if the browser crashed, but fixes the "Agent update not showing" issue.
              // To be safer, we only ignore draft if `draftData.content` is included in `selectedChapter.content` (append)? No.
              
              // Let's just use Server Content priority for now, as Agent usage implies server-side changes are important.
              // We will only load draft if server content is empty/null.
              
              if (selectedChapter.content && selectedChapter.content.length > 0) {
                   setEditorTitle(selectedChapter.title);
                   setEditorContent(selectedChapter.content);
                   // We should update the draft to match server content to avoid confusion later
                   // localStorage.setItem(draftKey, JSON.stringify({
                   //    title: selectedChapter.title,
                   //    content: selectedChapter.content,
                   //    timestamp: Date.now()
                   // }));
              } else {
                   setEditorTitle(draftData.title || selectedChapter.title);
                   setEditorContent(draftData.content || '');
              }
          }
        } catch (e) {
            console.error("Error parsing draft", e);
            setEditorTitle(selectedChapter.title);
            setEditorContent(selectedChapter.content || '');
        }
      } else {
        setEditorTitle(selectedChapter.title);
        setEditorContent(selectedChapter.content || '');
      }
      
      // Update ref to track changes for auto-save
      lastSavedContentRef.current = selectedChapter.content || '';
    } else {
      setEditorTitle('');
      setEditorContent('');
    }
  }, [selectedChapter]);

  // Sync editor content to active generation ref if user types while generating
  useEffect(() => {
      if (selectedChapter && activeGenerationsRef.current[selectedChapter.id]) {
          // If we are generating (continue/optimize), user typing should update the buffer
          // BUT optimize replaces content, so if user types, it might be conflict.
          // For continue, it appends.
          // Simple rule: keep ref in sync with editor so next chunk appends correctly.
          activeGenerationsRef.current[selectedChapter.id].content = editorContent;
      }
  }, [editorContent, selectedChapter]);

  // Auto-scroll to bottom when AI is generating content in the editor
  useEffect(() => {
    if (selectedChapter && generatingStatus[selectedChapter.id] && textareaRef.current) {
        // If generating type is NOT recommend (which updates sidebar, not editor)
        if (generatingStatus[selectedChapter.id] !== 'recommend') {
            textareaRef.current.scrollTop = textareaRef.current.scrollHeight;
        }
    }
  }, [editorContent, generatingStatus, selectedChapter]);

  // Local Storage Caching & Auto Save Logic
  useEffect(() => {
    if (!selectedChapter) return;

    // Save to local storage immediately on change
    const draftKey = `draft_chapter_${selectedChapter.id}`;
    const draftData = {
        title: editorTitle,
        content: editorContent,
        timestamp: Date.now()
    };
    localStorage.setItem(draftKey, JSON.stringify(draftData));

    // Clear existing timer
    if (autoSaveTimerRef.current) {
        clearInterval(autoSaveTimerRef.current);
    }

    // Set up auto-save if enabled and content changed
    if (autoSaveInterval > 0) {
        autoSaveTimerRef.current = setInterval(() => {
            if (editorContent !== lastSavedContentRef.current) {
                console.log("Auto saving...");
                handleSaveChapter(true); // true = silent/auto save
            }
        }, autoSaveInterval * 1000);
    }

    return () => {
        if (autoSaveTimerRef.current) {
            clearInterval(autoSaveTimerRef.current);
        }
    };
  }, [editorContent, editorTitle, autoSaveInterval, selectedChapter]);

  // Sync refs for navigation save
  useEffect(() => {
    editorContentRef.current = editorContent;
    editorTitleRef.current = editorTitle;
    selectedChapterRef.current = selectedChapter;
  }, [editorContent, editorTitle, selectedChapter]);

  // Trigger save when switching chapters or navigating away
  useEffect(() => {
    return () => {
      const chapter = selectedChapterRef.current;
      const content = editorContentRef.current;
      const title = editorTitleRef.current;
      const lastSaved = lastSavedContentRef.current;

      // Only save if we have a chapter and content has changed since last save
      if (chapter && content !== lastSaved) {
        console.log('Switching/Navigating, auto-saving chapter:', chapter.title);
        // Use fire-and-forget approach or ensure it completes
        // We cannot use await here as it might block or be cancelled, 
        // but for SPA navigation axios usually works.
        // We explicitly do NOT set state here to avoid unmounted component warnings.
        api.put(`/chapters/${chapter.id}`, {
          title: title,
          content: content
        }).then(() => {
            console.log('Navigation save successful');
            fetchNovels(); // Refresh global stats
        }).catch(error => {
          console.error('Failed to save on navigation:', error);
        });
      }
    };
  }, [selectedChapter]);

  const fetchAutoSaveConfig = async () => {
      // Replaced by fetchSystemConfigs
  };



  const fetchVolumes = async (novelId) => {
    try {
      const response = await api.get(`/volumes/novel/${novelId}`);
      setVolumes(response.data);
      
      // Handle Navigation State if present
      if (navigationState && navigationState.novel_id === novelId) {
          if (navigationState.type === 'chapter' && navigationState.id) {
               // Find chapter in volumes
               for (const volume of response.data) {
                   const foundChapter = volume.chapters?.find(c => c.id === navigationState.id);
                   if (foundChapter) {
                       setSelectedChapter(foundChapter);
                       return; // Found and set
                   }
               }
          }
      }

      // Fallback to localStorage or default
      // Try to restore last visited chapter if it belongs to this novel
      const lastContextStr = localStorage.getItem('last_visited_context');
      if (lastContextStr) {
          try {
              const lastContext = JSON.parse(lastContextStr);
              // Only use local storage if NO navigation state or if navigation state matches
              // Actually, navigation state should take precedence.
              // If we just navigated here, navigationState is set.
              
              if (lastContext.novelId === novelId && lastContext.chapterId) {
                  // If we are navigating to a specific chapter via Search, navigationState handles it above.
                  // If we are just switching novels via dropdown, navigationState might be null or just novel type.
                  
                  if (!navigationState || navigationState.type === 'novel') {
                     // Find chapter in volumes
                     for (const volume of response.data) {
                         const foundChapter = volume.chapters?.find(c => c.id === lastContext.chapterId);
                         if (foundChapter) {
                             setSelectedChapter(foundChapter);
                             break;
                         }
                     }
                  }
              }
          } catch (e) {
              console.error("Error restoring chapter from context", e);
          }
      }
    } catch (error) {
      console.error('Failed to fetch volumes:', error);
    }
  };

  // React to navigationState changes (e.g. searching for a chapter while already on this novel)
  useEffect(() => {
      if (navigationState && selectedNovel && navigationState.novel_id === selectedNovel.id) {
          if (navigationState.type === 'chapter') {
              // We need to find this chapter in current volumes
              for (const volume of volumes) {
                   const foundChapter = volume.chapters?.find(c => c.id === navigationState.id);
                   if (foundChapter) {
                       setSelectedChapter(foundChapter);
                       break;
                   }
              }
          }
      }
  }, [navigationState, volumes]);

  // Sync chapterMetaRef
  useEffect(() => { chapterMetaRef.current = chapterMeta; }, [chapterMeta]);

  // Subscribe to Summary Queue
  useEffect(() => {
    const unsubscribe = summaryQueue.subscribe((chapterId, status, data) => {
        setChapterMeta(prev => ({
            ...prev,
            [chapterId]: {
                ...prev[chapterId],
                summaryStatus: status,
                ...(data.summary ? { summary: data.summary } : {}),
                ...(data.contentHash ? { contentHash: data.contentHash } : {})
            }
        }));
    });
    return unsubscribe;
  }, []);

  // Initialize Chapter Meta when selected
  useEffect(() => {
    if (selectedChapter) {
        isSwitchingChapter.current = true;
        const initMeta = async () => {
             const currentHash = await hashContent(selectedChapter.content);
             
             setChapterMeta(prev => {
                 const currentMeta = prev[selectedChapter.id] || {};
                 // Determine initial status
                 let status = currentMeta.summaryStatus;
                 let baselineContent = currentMeta.baselineContent;
                 
                 // If status is generating, keep it.
                 // If status is pending, keep it.
                 // Otherwise, re-evaluate.
                 if (status !== '生成中' && status !== '队列中') {
                     if (!selectedChapter.summary && !currentMeta.summary) {
                         status = '未生成'; // Initial state
                     } else {
                         const dbHash = currentMeta.contentHash || selectedChapter.content_hash;
                         
                         if (dbHash !== currentHash) {
                             status = '已过期';
                         } else {
                             status = '已完成';
                             baselineContent = selectedChapter.content || ''; // Capture baseline content if fresh
                         }
                     }
                 }
                 
                 return {
                     ...prev,
                     [selectedChapter.id]: {
                         ...currentMeta,
                         summary: currentMeta.summary || selectedChapter.summary,
                         contentHash: currentMeta.contentHash || selectedChapter.content_hash,
                         summaryStatus: status,
                         baselineContent: baselineContent,
                         initialStatus: status // Store initial status
                     }
                 };
             });
        };
        initMeta();
    }
  }, [selectedChapter]);

  // Handle Editing & Auto-Generation Trigger
  useEffect(() => {
    if (!selectedChapter) return;

    // Ignore initial load or switch
    if (isSwitchingChapter.current) {
        isSwitchingChapter.current = false;
        return;
    }

    // User is editing (this effect runs on editorContent change)
    // Mark as editing
    setChapterMeta(prev => ({
        ...prev,
        [selectedChapter.id]: {
            ...prev[selectedChapter.id],
            isEditing: true
        }
    }));
    
    summaryQueue.removeFromQueue(selectedChapter.id);
    
    if (editTimerRef.current) clearTimeout(editTimerRef.current);
    
    const delay = systemConfigs.summaryAutoGenDelay * 1000;
    
    editTimerRef.current = setTimeout(async () => {
        // Stopped editing
        setChapterMeta(prev => ({
            ...prev,
            [selectedChapter.id]: {
                ...prev[selectedChapter.id],
                isEditing: false,
                lastEditTime: Date.now()
            }
        }));
        
        // Check if regeneration needed
        const currentHash = await hashContent(editorContent);
        const meta = chapterMetaRef.current[selectedChapter.id] || {};
        const dbHash = meta.contentHash; 
        const hasSummary = !!meta.summary;
        
        // "Regenerate if no summary exists or content has changed"
        if (!hasSummary || dbHash !== currentHash) {
            // Calculate change percentage for status update
            let changePercent = 100;
            if (meta.initialStatus === '已完成' && meta.baselineContent !== undefined) {
                changePercent = calculateChangePercentage(meta.baselineContent, editorContent);
            }

            // Update status to outdated if change exceeds threshold
            if (changePercent >= systemConfigs.summaryChangeThreshold) {
                 setChapterMeta(prev => ({
                    ...prev,
                    [selectedChapter.id]: {
                        ...prev[selectedChapter.id],
                        summaryStatus: '已过期'
                    }
                }));
            }

            // Check if global auto-gen is enabled
            if (!systemConfigs.summaryAutoGenEnabled) {
                console.log("Summary auto-gen disabled globally");
                return;
            }

            // Apply Threshold Check for auto-generation
            if (changePercent < systemConfigs.summaryChangeThreshold) {
                console.log("Change below threshold, skipping summary generation");
                return;
            }
            
            console.log("Adding to summary queue (auto-edited)", selectedChapter.title);
            summaryQueue.add(selectedChapter.id, 'auto-edited');
        } else {
            // Restore status if content reverted
            if (meta.summaryStatus === '已过期') {
                 setChapterMeta(prev => ({
                    ...prev,
                    [selectedChapter.id]: {
                        ...prev[selectedChapter.id],
                        summaryStatus: '已完成'
                    }
                }));
            }
            console.log("Content unchanged, skipping summary generation");
        }
    }, delay); // 30 seconds default
    
    return () => {
        if (editTimerRef.current) clearTimeout(editTimerRef.current);
    };
  }, [editorContent, systemConfigs.summaryAutoGenDelay, systemConfigs.summaryAutoGenEnabled]);

  const handleManualGenerate = () => {
      if (!selectedChapter) return;
      summaryQueue.add(selectedChapter.id, 'manual');
  };

  const handleCancelGenerate = () => {
      if (!selectedChapter) return;
      summaryQueue.removeFromQueue(selectedChapter.id);
      setChapterMeta(prev => ({
          ...prev,
          [selectedChapter.id]: {
              ...prev[selectedChapter.id],
              summaryStatus: '已取消'
          }
      }));
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Tab') {
      e.preventDefault();
      const textarea = textareaRef.current;
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;
      
      // Indent string: 2 full-width spaces for Chinese novel standard
      const indent = '　　'; 
      
      const newContent = editorContent.substring(0, start) + indent + editorContent.substring(end);
      
      setEditorContent(newContent);
      
      // Restore cursor position after state update
      setTimeout(() => {
          textarea.selectionStart = textarea.selectionEnd = start + indent.length;
      }, 0);
    }
  };

  const handleCreateVolume = async () => {
    if (!newVolumeTitle.trim() || !selectedNovel) return;
    try {
      // 自动生成分卷序号
      const volumeNumber = volumes.length + 1;
      const finalTitle = newVolumeTitle.startsWith(`第${volumeNumber}`)
        ? newVolumeTitle
        : `第${volumeNumber}卷 ${newVolumeTitle}`;

      await api.post('/volumes/', {
        novel_id: selectedNovel.id,
        title: finalTitle
      });
      setShowVolumeModal(false);
      setNewVolumeTitle('');
      fetchVolumes(selectedNovel.id);
      fetchNovels();
      addToast('分卷创建成功', 'success');
    } catch (error) {
      console.error('Failed to create volume:', error);
      addToast('分卷创建失败', 'error');
    }
  };

  const handleCreateChapter = async () => {
    if (!newChapterTitle.trim() || !selectedVolumeIdForChapter) return;
    try {
      // 找到当前分卷，计算该分卷下的章节序号
      const currentVolume = volumes.find(v => v.id === selectedVolumeIdForChapter);
      const chapterNumber = currentVolume ? (currentVolume.chapters?.length || 0) + 1 : 1;
      const finalTitle = newChapterTitle.startsWith(`第${chapterNumber}`)
        ? newChapterTitle
        : `第${chapterNumber}章 ${newChapterTitle}`;

      const response = await api.post('/chapters/', {
        volume_id: selectedVolumeIdForChapter,
        title: finalTitle,
        content: ''
      });
      setShowChapterModal(false);
      setNewChapterTitle('');
      fetchVolumes(selectedNovel.id);
      fetchNovels();
      addToast('章节创建成功', 'success');
      // Optionally select the new chapter
      // setSelectedChapter(response.data);
    } catch (error) {
      console.error('Failed to create chapter:', error);
      addToast('章节创建失败', 'error');
    }
  };

  // 编辑分卷
  const handleUpdateVolume = async (volumeId, newTitle) => {
    if (!newTitle.trim()) return;
    try {
      await api.put(`/volumes/${volumeId}`, { title: newTitle });
      fetchVolumes(selectedNovel.id);
      fetchNovels();
      addToast('分卷更新成功', 'success');
    } catch (error) {
      console.error('Failed to update volume:', error);
      addToast('分卷更新失败', 'error');
    }
  };

  // 编辑章节
  const handleUpdateChapterTitle = async (chapterId, newTitle) => {
    if (!newTitle.trim()) return;
    try {
      await api.put(`/chapters/${chapterId}`, { title: newTitle });
      fetchVolumes(selectedNovel.id);
      if (selectedChapter && selectedChapter.id === chapterId) {
        setSelectedChapter({ ...selectedChapter, title: newTitle });
      }
      addToast('章节更新成功', 'success');
    } catch (error) {
      console.error('Failed to update chapter:', error);
      addToast('章节更新失败', 'error');
    }
  };

  const handleQuickAddChapter = (volumeId) => {
      setSelectedVolumeIdForChapter(volumeId);
      setShowChapterModal(true);
  };

  const handleSaveChapter = async (isAutoSave = false) => {
    if (!selectedChapter) return;
    setIsSaving(true);
    try {
      await api.put(`/chapters/${selectedChapter.id}`, {
        title: editorTitle,
        content: editorContent
      });
      
      // Update last saved ref
      lastSavedContentRef.current = editorContent;

      // Clear local draft after successful server save
      // localStorage.removeItem(`draft_chapter_${selectedChapter.id}`);
      // Actually, keeping it might be safer, but maybe update timestamp?
      // For now, let's keep it sync.

      // Update local state to reflect changes without full refetch
      setVolumes(prevVolumes => prevVolumes.map(vol => ({
        ...vol,
        chapters: vol.chapters.map(ch => ch.id === selectedChapter.id ? { ...ch, title: editorTitle, content: editorContent } : ch)
      })));

      if (!isAutoSave) {
          addToast('保存成功', 'success');
      }
    } catch (error) {
      console.error('Failed to save chapter:', error);
      if (!isAutoSave) {
          addToast('保存失败', 'error');
      }
    } finally {
      setIsSaving(false);
    }
  };

  const handleOpenDelete = (type, item) => {
      setDeleteModalState({
          isOpen: true,
          type: type, // 'volume' or 'chapter'
          id: item.id,
          name: item.title
      });
  };

  const handleConfirmDelete = async () => {
      const { type, id } = deleteModalState;
      try {
          if (type === 'volume') {
              await api.delete(`/volumes/${id}`);
              addToast('分卷删除成功', 'success');
              // Clear selection if current chapter was in deleted volume
              // Logic: check if selectedChapter is in this volume
              const volume = volumes.find(v => v.id === id);
              if (volume && selectedChapter && volume.chapters.some(c => c.id === selectedChapter.id)) {
                  setSelectedChapter(null);
              }
          } else {
              await api.delete(`/chapters/${id}`);
              addToast('章节删除成功', 'success');
              if (selectedChapter && selectedChapter.id === id) {
                  setSelectedChapter(null);
              }
          }
          
          fetchVolumes(selectedNovel.id);
          await fetchNovels();
          setDeleteModalState({ isOpen: false, type: 'chapter', id: null, name: '' });
      } catch (error) {
          console.error(`Failed to delete ${type}:`, error);
          addToast('删除失败', 'error');
      }
  };

  const toggleVolumeCollapse = (volumeId) => {
    setCollapsedVolumes(prev => ({
      ...prev,
      [volumeId]: !prev[volumeId]
    }));
  };

  const [rightPanelMode, setRightPanelMode] = useState('default'); // 'default' | 'chat'
  const [chatMessages, setChatMessages] = useState([]); // [{role: 'user'|'ai', content: string}]
  const [chatInput, setChatInput] = useState('');
  const chatEndRef = useRef(null);

  useEffect(() => {
      if (rightPanelMode === 'chat') {
          chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }
  }, [chatMessages, rightPanelMode]);

  const handleSendChat = async () => {
      if (!chatInput.trim()) return;
      
      const instruction = chatInput;
      setChatInput('');
      
      // Add user message
      setChatMessages(prev => [...prev, { role: 'user', content: instruction }]);
      
      // Add AI placeholder
      setChatMessages(prev => [...prev, { role: 'ai', content: '正在根据您的建议修改内容...', isTyping: true }]);
      
      // Call AI
      await handleAIWriting('instruction_edit', instruction);
      
      // Update AI message to done
      setChatMessages(prev => {
          const newMsgs = [...prev];
          const lastMsg = newMsgs[newMsgs.length - 1];
          if (lastMsg.role === 'ai' && lastMsg.isTyping) {
              lastMsg.content = '已完成修改。';
              lastMsg.isTyping = false;
          }
          return newMsgs;
      });
  };

  const handleRevertContent = () => {
      if (contentBeforeAIEdit !== null) {
          setEditorContent(contentBeforeAIEdit);
          // Also revert active generation task to prevent it from overwriting
          if (selectedChapter && activeGenerationsRef.current[selectedChapter.id]) {
              activeGenerationsRef.current[selectedChapter.id].content = contentBeforeAIEdit;
          }
          setContentBeforeAIEdit(null);
          addToast('已回退到修改前状态', 'success');
      }
  };

  const handleAIWriting = async (type, instruction = '') => {
      if (!selectedNovel || !selectedChapter) {
          addToast('请先选择章节', 'error');
          return;
      }
      
      const currentChapterId = selectedChapter.id;
      
      // Update UI state
      setGeneratingStatus(prev => ({ ...prev, [currentChapterId]: type }));
      
      // Save current content for revert if this is an edit operation
      if (type === 'optimize' || type === 'instruction_edit') {
          setContentBeforeAIEdit(editorContent);
      } else {
          setContentBeforeAIEdit(null);
      }

      // Initialize active task ref
      activeGenerationsRef.current[currentChapterId] = {
          type: type,
          content: editorContent, // Start with current content
          reader: null
      };
      
      if (type === 'recommend') {
          setRecommendations(prev => ({ ...prev, [currentChapterId]: '' }));
      }

      try {
          const baseURL = api.defaults.baseURL || '/api';
          const token = localStorage.getItem('token');
          const response = await fetch(`${baseURL}/writing/generate_stream`, {
              method: 'POST',
              headers: {
                  'Content-Type': 'application/json',
                  'Authorization': `Bearer ${token}`
              },
              body: JSON.stringify({
                  novel_id: selectedNovel.id,
                  chapter_id: currentChapterId,
                  content: editorContent,
                  type: type,
                  style_id: selectedStyleId || null,
                  user_instruction: instruction // Pass instruction if any
              })
          });
          
          if (!response.ok) {
              throw new Error('Network response was not ok');
          }

          const reader = response.body.getReader();
          // Store reader to allow cancellation if needed (though we don't cancel on switch anymore)
          if (activeGenerationsRef.current[currentChapterId]) {
              activeGenerationsRef.current[currentChapterId].reader = reader;
          }

          const decoder = new TextDecoder();
          let done = false;
          let firstChunk = true;

          while (!done) {
              const { value, done: doneReading } = await reader.read();
              done = doneReading;
              
              if (value) {
                  const chunk = decoder.decode(value, { stream: true });
                  
                  // Check for stream error
                  if (chunk.startsWith('Error: ')) {
                      const errorMessage = chunk.replace('Error: ', '');
                      addToast(errorMessage, 'error');
                      throw new Error(errorMessage);
                  }

                  if (type === 'recommend') {
                      setRecommendations(prev => ({
                          ...prev,
                          [currentChapterId]: (prev[currentChapterId] || '') + chunk
                      }));
                  } else {
                      // Update Ref Content
                      const task = activeGenerationsRef.current[currentChapterId];
                      if (!task) break; // Task cancelled or cleared

                      if (type === 'optimize' || type === 'instruction_edit') {
                          if (firstChunk) {
                              task.content = chunk;
                              firstChunk = false;
                          } else {
                              task.content += chunk;
                          }
                      } else {
                          // continue
                          if (firstChunk) {
                              task.content += "\n\n" + chunk;
                              firstChunk = false;
                          } else {
                              task.content += chunk;
                          }
                      }

                      // Update Editor if visible
                      if (selectedChapterRef.current?.id === currentChapterId) {
                          setEditorContent(task.content);
                      }
                      
                      // Update Volume State (Throttled ideally, but here direct)
                      // We need to update volumes so if user switches back, it's there (though Ref handles that)
                      // But mainly for persistence?
                      // Let's rely on Ref for live switching, and update volumes at end.
                  }
              }
          }
          
          // Finalize
          if (type !== 'recommend') {
              const finalContent = activeGenerationsRef.current[currentChapterId]?.content;
              if (finalContent) {
                  // Update volumes state
                  setVolumes(prevVolumes => prevVolumes.map(vol => ({
                      ...vol,
                      chapters: vol.chapters.map(ch => ch.id === currentChapterId ? { ...ch, content: finalContent } : ch)
                  })));
                  
                  // Auto-save to backend
                  try {
                      await api.put(`/chapters/${currentChapterId}`, {
                          title: selectedChapterRef.current?.id === currentChapterId ? editorTitleRef.current : (volumes.find(v => v.chapters.some(c => c.id === currentChapterId))?.chapters.find(c => c.id === currentChapterId)?.title || 'Untitled'),
                          content: finalContent
                      });
                      fetchNovels();
                  } catch (e) {
                      console.error("Auto-save after generation failed", e);
                  }
              }
          }

          if (selectedChapterRef.current?.id === currentChapterId) {
              addToast('生成完成', 'success');
          }
      } catch (error) {
          if (error.name !== 'AbortError') {
             console.error('AI Writing failed:', error);
             addToast('生成失败，请重试', 'error');
          }
      } finally {
          setGeneratingStatus(prev => {
              const next = { ...prev };
              delete next[currentChapterId];
              return next;
          });
          // Clean up ref if needed? Or keep for cache?
          // If we keep it, it helps switching back.
          // But if we saved to volumes, we don't strictly need it in Ref anymore,
          // UNLESS user is still typing.
          // Let's keep it until next generation or chapter reload.
      }
  };

  const handlePreviewPrompt = async (type) => {
    if (!selectedNovel || !selectedChapter) {
        addToast('请先选择章节', 'error');
        return;
    }
    
    try {
        const response = await api.post('/writing/preview_prompt', {
            novel_id: selectedNovel.id,
            chapter_id: selectedChapter.id,
            content: editorContent,
            type: type,
            style_id: selectedStyleId || null
        });
        
        setPreviewPromptContent(response.data.content);
        setShowPromptPreview(true);
    } catch (error) {
        console.error('Failed to preview prompt:', error);
        addToast('获取提示词失败', 'error');
    }
  };

  return (
    <div className="flex h-full bg-literary-50">
      {/* 章节列表侧边栏 */}
      <div 
        className={`${isSidebarOpen ? 'w-64 border-r' : 'w-0 border-none'} bg-literary-50 border-literary-200 flex flex-col transition-all duration-300 overflow-hidden relative shadow-inner`}
      >
        <div className="p-4 border-b border-literary-200 flex flex-col min-w-[16rem]">
            {/* Novel Selector Row */}
            <div className="flex items-center gap-2 mb-3">
                 <div className="relative flex-1">
                    <select 
                        className="w-full p-2 border border-literary-200 rounded-lg appearance-none bg-white pr-8 focus:outline-none focus:ring-2 focus:ring-brand-500 text-slate-700 text-sm font-medium"
                        value={selectedNovel?.id || ''}
                        onChange={(e) => setSelectedNovel(novels.find(n => n.id === e.target.value))}
                    >
                        {novels.map(novel => (
                            <option key={novel.id} value={novel.id}>{novel.title}</option>
                        ))}
                        {novels.length === 0 && <option>无小说</option>}
                    </select>
                    <ChevronDown className="absolute right-2 top-3 w-4 h-4 text-slate-400 pointer-events-none" />
                </div>
                <button 
                    onClick={() => setIsSidebarOpen(false)}
                    className="p-2 text-slate-400 hover:text-slate-600 hover:bg-literary-100 rounded-lg transition-colors"
                    title="收起侧边栏"
                >
                    <ChevronLeft className="w-4 h-4" />
                </button>
            </div>

            {/* Action Buttons */}
            <div className="flex gap-2">
                {/* Create Button */}
                <div className="relative flex-1">
                    <button 
                        onClick={() => setShowCreateMenu(!showCreateMenu)}
                        className="w-full flex items-center justify-center gap-2 px-3 py-2 border border-literary-200 rounded-lg hover:bg-white hover:shadow-sm text-sm text-slate-600 transition-all bg-literary-50/50"
                    >
                        <Plus className="w-4 h-4" />
                        新建
                    </button>
                    
                    {showCreateMenu && (
                        <div className="absolute top-full left-0 w-full mt-1 bg-white border border-literary-200 rounded-lg shadow-xl z-10 overflow-hidden">
                            <button 
                                className="w-full text-left px-4 py-2 hover:bg-literary-50 text-sm flex items-center gap-2 text-slate-700"
                                onClick={() => {
                                    setShowCreateMenu(false);
                                    setShowVolumeModal(true);
                                }}
                            >
                                <BookOpen className="w-4 h-4 text-brand-500" /> 新建分卷
                            </button>
                            <button 
                                className="w-full text-left px-4 py-2 hover:bg-literary-50 text-sm flex items-center gap-2 text-slate-700"
                                onClick={() => {
                                    setShowCreateMenu(false);
                                    if (volumes.length > 0) {
                                        setSelectedVolumeIdForChapter(volumes[0].id);
                                    }
                                    setShowChapterModal(true);
                                }}
                            >
                                <FileText className="w-4 h-4 text-emerald-500" /> 新建章节
                            </button>
                        </div>
                    )}
                </div>

                {/* Export Button */}
                <button 
                    onClick={() => setShowExportModal(true)}
                    className="flex items-center justify-center gap-2 px-3 py-2 border border-literary-200 rounded-lg hover:bg-white hover:shadow-sm text-sm text-slate-600 transition-all bg-literary-50/50"
                    title="导出小说"
                >
                    <Download className="w-4 h-4" />
                </button>
            </div>
        </div>

        {/* Volume/Chapter List */}
        <div className="flex-1 overflow-auto p-2 scrollbar-thin">
            {volumes.map(volume => (
                <div key={volume.id} className="mb-1">
                    <div 
                        onClick={() => toggleVolumeCollapse(volume.id)}
                        className="cursor-pointer rounded-lg" // Removed hover:bg-gray-50 as ChapterItem handles it
                    >
                        <ChapterItem
                            title={volume.title}
                            isVolume
                            icon={
                                collapsedVolumes[volume.id] ?
                                <ChevronDown className="w-4 h-4 transform -rotate-90 text-slate-400" /> :
                                <ChevronDown className="w-4 h-4 text-slate-400" />
                            }
                            onEdit={(newTitle) => handleUpdateVolume(volume.id, newTitle)}
                            actions={
                                <div className="flex items-center gap-1">
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation(); // Double check, though ChapterItem handles it
                                            handleQuickAddChapter(volume.id);
                                        }}
                                        className="p-1 hover:bg-literary-200 rounded text-slate-400 hover:text-brand-600 transition-colors"
                                        title="在此分卷添加章节"
                                    >
                                        <Plus className="w-3 h-3" />
                                    </button>
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            handleOpenDelete('volume', volume);
                                        }}
                                        className="p-1 hover:bg-red-50 rounded text-slate-400 hover:text-red-600 transition-colors"
                                        title="删除分卷"
                                    >
                                        <Trash2 className="w-3 h-3" />
                                    </button>
                                </div>
                            }
                        />
                    </div>
                    
                    {!collapsedVolumes[volume.id] && volume.chapters && volume.chapters.map(chapter => (
                        <div key={chapter.id} onClick={() => setSelectedChapter(chapter)}>
                            <ChapterItem
                                title={chapter.title}
                                indent
                                active={selectedChapter?.id === chapter.id}
                                onEdit={(newTitle) => handleUpdateChapterTitle(chapter.id, newTitle)}
                                actions={
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            handleOpenDelete('chapter', chapter);
                                        }}
                                        className="p-1 hover:bg-red-50 rounded text-slate-400 hover:text-red-600 transition-colors"
                                        title="删除章节"
                                    >
                                        <Trash2 className="w-3 h-3" />
                                    </button>
                                }
                            />
                        </div>
                    ))}
                </div>
            ))}
            {volumes.length === 0 && (
                <div className="text-center text-slate-400 mt-10 text-sm italic">
                    暂无章节，请先新建分卷
                </div>
            )}
        </div>
      </div>

      {/* 编辑区 */}
      <div className="flex-1 flex flex-col bg-white shadow-lg z-10">
        {selectedChapter ? (
            <>
                {/* 工具栏 */}
                <div className="bg-white/80 backdrop-blur border-b border-literary-200 px-6 py-3 flex items-center justify-between relative">
                    <div className="flex items-center gap-2">
                        {!isSidebarOpen && (
                             <button 
                                 onClick={() => setIsSidebarOpen(true)}
                                 className="p-1 mr-2 text-slate-400 hover:text-slate-600 hover:bg-literary-50 rounded-lg transition-colors"
                                 title="展开侧边栏"
                             >
                                 <Sidebar className="w-5 h-5" />
                             </button>
                        )}
                        <button 
                            onClick={() => setShowSearch(!showSearch)}
                            className={`px-3 py-1.5 rounded-lg flex items-center gap-2 text-sm transition-colors ${showSearch ? 'bg-brand-50 text-brand-600' : 'hover:bg-literary-50 text-slate-600'}`}
                        >
                            <Search className="w-4 h-4" />
                            查找/替换
                        </button>
                    </div>
                    <div className="flex items-center gap-4">
                        <span className="text-xs font-medium text-slate-400 bg-literary-50 px-2 py-1 rounded-full">字数：{editorContent.length}</span>
                        <button 
                            onClick={() => handleSaveChapter(false)}
                            disabled={isSaving}
                            className="flex items-center gap-2 px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 disabled:opacity-50 shadow-sm transition-all"
                        >
                            <Save className="w-4 h-4" />
                            {isSaving ? '保存中...' : '保存'}
                        </button>
                    </div>
                </div>

                {/* 编辑器主体 */}
                <div className="flex-1 flex flex-col relative h-full overflow-hidden bg-white">
                    {/* Search Popover - Draggable */}
                    {showSearch && (
                        <div 
                            ref={searchPopoverRef}
                            className="fixed bg-white rounded-xl shadow-xl border border-literary-200 p-4 w-80 z-50"
                            style={searchPos ? { left: searchPos.x, top: searchPos.y } : { top: '120px', right: '350px' }}
                        >
                            <div 
                                className="flex justify-between items-center mb-3 cursor-move select-none border-b border-literary-100 pb-2"
                                onMouseDown={handleMouseDown}
                            >
                                <h4 className="font-serif font-semibold text-slate-700">查找与替换</h4>
                                <div className="flex items-center gap-2">
                                    {searchText && matchCount > 0 && (
                                        <span className="text-xs text-slate-500 bg-literary-100 px-2 py-1 rounded-full">
                                            {currentMatchIndex} / {matchCount}
                                        </span>
                                    )}
                                    <button 
                                        onClick={() => setShowSearch(false)} 
                                        className="text-slate-400 hover:text-slate-600"
                                        onMouseDown={(e) => e.stopPropagation()}
                                    >
                                        <X className="w-4 h-4" />
                                    </button>
                                </div>
                            </div>
                            <div className="space-y-3">
                                <input 
                                    type="text" 
                                    placeholder="查找内容" 
                                    className="w-full p-2 border border-literary-200 rounded-lg text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                                    value={searchText}
                                    onChange={(e) => setSearchText(e.target.value)}
                                    autoFocus
                                />
                                <input 
                                    type="text" 
                                    placeholder="替换为" 
                                    className="w-full p-2 border border-literary-200 rounded-lg text-sm focus:ring-2 focus:ring-brand-500 focus:outline-none"
                                    value={replaceText}
                                    onChange={(e) => setReplaceText(e.target.value)}
                                />
                                <div className="flex gap-2 justify-end">
                                    <button 
                                        onClick={handleFind}
                                        className="px-3 py-1.5 bg-literary-50 text-slate-600 rounded-lg text-xs hover:bg-literary-100 border border-literary-200"
                                    >
                                        查找下一个
                                    </button>
                                    <button 
                                        onClick={handleReplace}
                                        className="px-3 py-1.5 bg-literary-50 text-slate-600 rounded-lg text-xs hover:bg-literary-100 border border-literary-200"
                                    >
                                        替换
                                    </button>
                                    <button 
                                        onClick={handleReplaceAll}
                                        className="px-3 py-1.5 bg-brand-600 text-white rounded-lg text-xs hover:bg-brand-700"
                                    >
                                        全部替换
                                    </button>
                                </div>
                            </div>
                        </div>
                    )}

                {/* Fixed Title Area */}
                <div className="px-10 pt-10 pb-4 flex-shrink-0 max-w-4xl mx-auto w-full">
                    <input
                        type="text"
                        placeholder="章节标题"
                        className="text-3xl font-serif font-bold w-full border-none outline-none text-slate-900 placeholder-slate-300 bg-transparent"
                        value={editorTitle}
                        onChange={(e) => setEditorTitle(e.target.value)}
                    />
                </div>
                
                {/* Scrollable Content Area */}
                <div className="flex-1 px-10 pb-10 min-h-0 overflow-y-auto max-w-4xl mx-auto w-full scrollbar-thin">
                    <textarea
                        ref={textareaRef}
                        className="w-full h-full resize-none border-none outline-none text-slate-800 leading-relaxed text-lg font-serif bg-transparent placeholder-slate-300 selection:bg-brand-100"
                        placeholder="开始写作..."
                        value={editorContent}
                        onChange={(e) => setEditorContent(e.target.value)}
                        onKeyDown={handleKeyDown}
                    />
                </div>
            </div>
        </>
    ) : (
        <div className="flex-1 flex flex-col items-center justify-center text-slate-300 bg-literary-50">
            <BookOpen className="w-16 h-16 mb-4 opacity-20" />
            <p className="font-serif text-lg">请选择或新建章节开始写作</p>
        </div>
    )}
      </div>

      {/* AI助手面板 */}
      <div className="w-80 bg-literary-50 border-l border-literary-200 flex flex-col shadow-inner z-20">
        {rightPanelMode === 'chat' ? (
            <div className="flex flex-col h-full">
                <div className="p-4 border-b border-literary-200 flex justify-between items-center bg-white/50 backdrop-blur">
                    <h3 className="font-serif font-bold text-slate-800 flex items-center gap-2">
                        <MessageSquare className="w-5 h-5 text-violet-600" />
                        对话修改
                    </h3>
                    <div className="flex gap-2">
                         {contentBeforeAIEdit && (
                             <button
                                 onClick={handleRevertContent}
                                 className="p-1 hover:bg-amber-100 text-amber-600 rounded-lg transition-colors"
                                 title="撤销修改"
                             >
                                 <Undo className="w-4 h-4" />
                             </button>
                         )}
                        <button 
                            onClick={() => setRightPanelMode('default')}
                            className="p-1 hover:bg-literary-200 text-slate-400 hover:text-slate-600 rounded-lg transition-colors"
                        >
                            <X className="w-5 h-5" />
                        </button>
                    </div>
                </div>
                
                <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-literary-50 scrollbar-thin">
                    {chatMessages.length === 0 && (
                        <div className="text-center text-slate-400 text-sm mt-10 space-y-2">
                            <Sparkles className="w-8 h-8 mx-auto text-slate-300" />
                            <p>请输入您的修改建议</p>
                            <p>AI将为您实时修改章节内容</p>
                        </div>
                    )}
                    {chatMessages.map((msg, idx) => (
                        <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                            <div className={`max-w-[85%] p-3 rounded-2xl text-sm leading-relaxed shadow-sm ${
                                msg.role === 'user' 
                                ? 'bg-violet-600 text-white rounded-br-none' 
                                : 'bg-white border border-literary-100 text-slate-700 rounded-bl-none'
                            }`}>
                                {msg.content}
                                {msg.isTyping && <span className="inline-block w-1 h-4 ml-1 align-middle bg-slate-400 animate-pulse">|</span>}
                            </div>
                        </div>
                    ))}
                    <div ref={chatEndRef} />
                </div>

                <div className="p-3 border-t border-literary-200 bg-white">
                    <div className="relative">
                        <textarea
                            className="w-full p-3 pr-10 border border-literary-200 rounded-xl focus:ring-2 focus:ring-violet-500 focus:border-violet-500 resize-none text-sm max-h-32 shadow-inner bg-literary-50 focus:bg-white transition-colors outline-none"
                            rows="3"
                            placeholder="例如：把这段对话改得更幽默一点..."
                            value={chatInput}
                            onChange={(e) => setChatInput(e.target.value)}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter' && !e.shiftKey) {
                                    e.preventDefault();
                                    handleSendChat();
                                }
                            }}
                        />
                        <button
                            onClick={handleSendChat}
                            disabled={!chatInput.trim() || !!generatingStatus[selectedChapter?.id]}
                            className="absolute right-2 bottom-2 p-2 bg-violet-600 text-white rounded-lg hover:bg-violet-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-sm"
                        >
                            <Sparkles className="w-4 h-4" />
                        </button>
                    </div>
                </div>
            </div>
        ) : (
            <>
        <div className="p-4 border-b border-literary-200 bg-white/50 backdrop-blur">
          <div className="flex items-center gap-2 mb-4">
            <Sparkles className="w-5 h-5 text-brand-600" />
            <h3 className="font-serif font-bold text-slate-800">AI写作助手</h3>
          </div>
          
          <div className="mb-4">
              <label className="block text-xs font-medium text-slate-500 mb-1">写作风格</label>
              <select 
                  className="w-full p-2 border border-literary-200 rounded-lg text-sm bg-white focus:ring-2 focus:ring-brand-500 outline-none"
                  value={selectedStyleId}
                  onChange={(e) => setSelectedStyleId(e.target.value)}
              >
                  <option value="">默认风格</option>
                  {authorStyles.map(style => (
                      <option key={style.id} value={style.id}>{style.name}</option>
                  ))}
              </select>
          </div>

          <div className="space-y-2">
            <div className="flex gap-1">
                <button 
                    onClick={() => handleAIWriting('continue')}
                    disabled={!!generatingStatus[selectedChapter?.id]}
                    className="flex-1 px-3 py-2 bg-brand-50 text-brand-700 rounded-lg hover:bg-brand-100 text-sm flex justify-center items-center border border-brand-100 transition-colors shadow-sm"
                >
                {generatingStatus[selectedChapter?.id] === 'continue' ? '生成中...' : '智能续写'}
                </button>
                <button 
                    onClick={() => handlePreviewPrompt('continue')}
                    className="px-2 py-2 bg-literary-100 text-slate-500 rounded-lg hover:bg-literary-200 text-sm flex justify-center items-center transition-colors"
                    title="查看提示词"
                >
                    <Eye className="w-4 h-4" />
                </button>
            </div>
            
            <div className="flex gap-1">
                <button 
                    onClick={() => handleAIWriting('optimize')}
                    disabled={!!generatingStatus[selectedChapter?.id]}
                    className="flex-1 px-3 py-2 bg-slate-100 text-slate-700 rounded-lg hover:bg-slate-200 text-sm flex justify-center items-center border border-slate-200 transition-colors shadow-sm"
                >
                {generatingStatus[selectedChapter?.id] === 'optimize' ? '生成中...' : '优化章节'}
                </button>
                <button 
                    onClick={() => handlePreviewPrompt('optimize')}
                    className="px-2 py-2 bg-literary-100 text-slate-500 rounded-lg hover:bg-literary-200 text-sm flex justify-center items-center transition-colors"
                    title="查看提示词"
                >
                    <Eye className="w-4 h-4" />
                </button>
            </div>

            <div className="flex gap-1">
                <button 
                    onClick={() => handleAIWriting('recommend')}
                    disabled={!!generatingStatus[selectedChapter?.id]}
                    className="flex-1 px-3 py-2 bg-emerald-50 text-emerald-700 rounded-lg hover:bg-emerald-100 text-sm flex justify-center items-center border border-emerald-100 transition-colors shadow-sm"
                >
                {generatingStatus[selectedChapter?.id] === 'recommend' ? '生成中...' : '智能推荐'}
                </button>
                <button 
                    onClick={() => handlePreviewPrompt('recommend')}
                    className="px-2 py-2 bg-literary-100 text-slate-500 rounded-lg hover:bg-literary-200 text-sm flex justify-center items-center transition-colors"
                    title="查看提示词"
                >
                    <Eye className="w-4 h-4" />
                </button>
            </div>

            <div className="flex gap-1 mt-4 border-t border-literary-200 pt-4">
                {contentBeforeAIEdit ? (
                    <button
                        onClick={handleRevertContent}
                        className="flex-1 px-3 py-2 bg-amber-50 text-amber-700 rounded-lg hover:bg-amber-100 text-sm flex justify-center items-center gap-2 border border-amber-100 transition-colors shadow-sm"
                    >
                        <Undo className="w-4 h-4" />
                        撤销AI修改
                    </button>
                ) : (
                    <>
                    <button
                        onClick={() => setRightPanelMode('chat')}
                        disabled={!!generatingStatus[selectedChapter?.id]}
                        className="flex-1 px-3 py-2 bg-violet-50 text-violet-700 rounded-lg hover:bg-violet-100 text-sm flex justify-center items-center gap-2 border border-violet-100 transition-colors shadow-sm"
                    >
                        <MessageSquare className="w-4 h-4" />
                        {generatingStatus[selectedChapter?.id] === 'instruction_edit' ? '生成中...' : '对话修改'}
                    </button>
                    <button 
                        onClick={() => handlePreviewPrompt('instruction_edit')}
                        className="px-2 py-2 bg-literary-100 text-slate-500 rounded-lg hover:bg-literary-200 text-sm flex justify-center items-center transition-colors"
                        title="查看提示词"
                    >
                        <Eye className="w-4 h-4" />
                    </button>
                    </>
                )}
            </div>
          </div>
        </div>

        {selectedChapter && (
            <div className="p-4 border-b border-literary-200">
                <div 
                    className="flex items-center justify-between mb-2 cursor-pointer hover:bg-literary-100 rounded-lg p-2 -mx-2 transition-colors"
                    onClick={() => setIsSummaryExpanded(!isSummaryExpanded)}
                >
                    <div className="flex items-center gap-2">
                        <h4 className="font-bold text-slate-700 text-sm">章节摘要</h4>
                        {isSummaryExpanded ? <ChevronDown className="w-4 h-4 text-slate-400" /> : <ChevronRight className="w-4 h-4 text-slate-400" />}
                    </div>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full border ${
                        (chapterMeta[selectedChapter.id]?.summaryStatus === '已完成') ? 'bg-emerald-50 text-emerald-700 border-emerald-100' :
                        (chapterMeta[selectedChapter.id]?.summaryStatus === '生成中') ? 'bg-brand-50 text-brand-700 border-brand-100' :
                        (chapterMeta[selectedChapter.id]?.summaryStatus === '队列中') ? 'bg-amber-50 text-amber-700 border-amber-100' :
                        'bg-slate-100 text-slate-500 border-slate-200'
                    }`}>
                        {chapterMeta[selectedChapter.id]?.summaryStatus || '未生成'}
                    </span>
                </div>
                
                {isSummaryExpanded && (
                    <>
                        <div className="mb-3">
                            {chapterMeta[selectedChapter.id]?.summary ? (
                                <p className="text-xs text-slate-600 leading-relaxed max-h-40 overflow-y-auto scrollbar-thin">
                                    {chapterMeta[selectedChapter.id].summary}
                                </p>
                            ) : (
                                <p className="text-xs text-slate-400 italic">暂无摘要</p>
                            )}
                        </div>
                        
                        <div className="flex gap-2">
                            {(chapterMeta[selectedChapter.id]?.summaryStatus === '生成中' || chapterMeta[selectedChapter.id]?.summaryStatus === '队列中') ? (
                                <button 
                                    onClick={(e) => { e.stopPropagation(); handleCancelGenerate(); }}
                                    className="flex-1 px-3 py-1.5 bg-red-50 text-red-600 rounded-lg text-xs hover:bg-red-100 border border-red-100 transition-colors"
                                >
                                    取消生成
                                </button>
                            ) : (
                                <button 
                                    onClick={(e) => { e.stopPropagation(); handleManualGenerate(); }}
                                    className="flex-1 px-3 py-1.5 bg-brand-50 text-brand-600 rounded-lg text-xs hover:bg-brand-100 border border-brand-100 transition-colors"
                                >
                                    手动生成摘要
                                </button>
                            )}
                        </div>
                        
                        {chapterMeta[selectedChapter.id]?.summaryStatus === '已过期' && (
                            <p className="text-xs text-amber-500 mt-2">内容已更新，建议重新生成</p>
                        )}
                    </>
                )}
            </div>
        )}

        <div className="flex-1 p-4 overflow-auto scrollbar-thin">
          <div className="bg-white rounded-xl p-4 mb-3 border border-literary-200 shadow-sm">
            <p className="text-sm font-bold text-slate-700 mb-2 flex items-center gap-2">
                <Sparkles className="w-3 h-3 text-emerald-500" />
                智能推荐 / 建议：
            </p>
            {selectedChapter && recommendations[selectedChapter.id] ? (
                <p className="text-sm text-slate-600 whitespace-pre-wrap leading-relaxed">
                    {recommendations[selectedChapter.id]}
                </p>
            ) : (
                <p className="text-sm text-slate-400 italic">
                    点击“智能推荐”按钮获取当前内容的优化建议和情节发展方向...
                </p>
            )}
          </div>
        </div>
        </>
        )}
      </div>

      {/* Modals */}
      <Modal 
        isOpen={showVolumeModal} 
        onClose={() => setShowVolumeModal(false)}
        title="新建分卷"
      >
        <div className="space-y-4">
            <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">分卷名称</label>
                <input 
                    type="text" 
                    className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                    placeholder="例如：第一卷 初出茅庐"
                    value={newVolumeTitle}
                    onChange={(e) => setNewVolumeTitle(e.target.value)}
                />
            </div>
            <button 
                onClick={handleCreateVolume}
                className="w-full bg-indigo-600 text-white py-2 rounded hover:bg-indigo-700"
            >
                创建
            </button>
        </div>
      </Modal>

      <Modal 
        isOpen={showChapterModal} 
        onClose={() => setShowChapterModal(false)}
        title="新建章节"
      >
        <div className="space-y-4">
            <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">选择分卷</label>
                <select 
                    className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                    value={selectedVolumeIdForChapter}
                    onChange={(e) => setSelectedVolumeIdForChapter(e.target.value)}
                >
                    {volumes.map(vol => (
                        <option key={vol.id} value={vol.id}>{vol.title}</option>
                    ))}
                </select>
            </div>
            <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">章节名称</label>
                <input 
                    type="text" 
                    className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                    placeholder="例如：第一章 穿越"
                    value={newChapterTitle}
                    onChange={(e) => setNewChapterTitle(e.target.value)}
                />
            </div>
            <button 
                onClick={handleCreateChapter}
                className="w-full bg-indigo-600 text-white py-2 rounded hover:bg-indigo-700"
            >
                创建
            </button>
        </div>
      </Modal>

      <ExportModal 
        isOpen={showExportModal}
        onClose={() => setShowExportModal(false)}
        novel={selectedNovel}
        volumes={volumes}
      />

      <SafetyDeleteModal
        isOpen={deleteModalState.isOpen}
        onClose={() => setDeleteModalState(prev => ({ ...prev, isOpen: false }))}
        onConfirm={handleConfirmDelete}
        title={`删除${deleteModalState.type === 'volume' ? '分卷' : '章节'}`}
        itemName={deleteModalState.name}
        itemType={deleteModalState.type === 'volume' ? '分卷' : '章节'}
      />

      <Modal 
          isOpen={showPromptPreview} 
          onClose={() => setShowPromptPreview(false)}
          title="提示词预览"
      >
          <div className="space-y-4">
              <div className="bg-gray-50 p-3 rounded-lg border border-gray-200 overflow-auto max-h-96">
                  <pre className="text-xs text-gray-700 whitespace-pre-wrap font-mono">
                      {previewPromptContent}
                  </pre>
              </div>
              <div className="flex justify-end">
                  <button 
                      onClick={() => setShowPromptPreview(false)}
                      className="px-4 py-2 bg-gray-200 text-gray-700 rounded hover:bg-gray-300 text-sm"
                  >
                      关闭
                  </button>
              </div>
          </div>
      </Modal>

    </div>
  );
};
