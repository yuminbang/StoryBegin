import api from '../lib/api';

class SummaryQueue {
  constructor() {
    this.queue = [];
    this.isProcessing = false;
    this.listeners = [];
  }

  subscribe(callback) {
    this.listeners.push(callback);
    return () => {
      this.listeners = this.listeners.filter(cb => cb !== callback);
    };
  }

  emit(chapterId, status, data = {}) {
    this.listeners.forEach(cb => cb(chapterId, status, data));
  }

  async add(chapterId, priority = 'normal') {
    const existingIndex = this.queue.findIndex(item => item.chapterId === chapterId);
    if (existingIndex !== -1) {
      const existing = this.queue[existingIndex];
      if (priority === 'manual' && existing.priority !== 'manual') {
        existing.priority = 'manual';
        this.sortQueue();
      }
      return;
    }

    this.queue.push({ chapterId, priority, addedAt: Date.now() });
    this.sortQueue();
    this.emit(chapterId, '队列中'); 
    this.process();
  }

  sortQueue() {
    const pOrder = { 'manual': 3, 'auto-edited': 2, 'auto-new': 1, 'normal': 0 };
    this.queue.sort((a, b) => {
      if (pOrder[a.priority] !== pOrder[b.priority]) {
          return pOrder[b.priority] - pOrder[a.priority];
      }
      return a.addedAt - b.addedAt;
    });
  }

  removeFromQueue(chapterId) {
    const index = this.queue.findIndex(item => item.chapterId === chapterId);
    if (index !== -1) {
      this.queue.splice(index, 1);
    }
  }

  async process() {
    if (this.isProcessing) return;
    if (this.queue.length === 0) return;

    this.isProcessing = true;
    
    try {
        while (this.queue.length > 0) {
            const task = this.queue.shift();
            const { chapterId } = task;
            
            this.emit(chapterId, '生成中');

            try {
                const response = await api.post(`/chapters/${chapterId}/summary`);
                const { summary, content_hash } = response.data;
                this.emit(chapterId, '已完成', { summary, contentHash: content_hash });
            } catch (error) {
                console.error(`Summary generation failed for ${chapterId}:`, error);
                this.emit(chapterId, '生成失败');
            }

            // Wait 5 seconds
            await new Promise(resolve => setTimeout(resolve, 5000));
        }
    } finally {
        this.isProcessing = false;
    }
  }
}

export const summaryQueue = new SummaryQueue();
