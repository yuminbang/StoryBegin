import { create } from 'zustand';
import {
  applyNodeChanges,
  applyEdgeChanges,
  addEdge,
} from 'reactflow';
import { getLayoutedElements } from '../utils/layoutEngine';

const useMindMapStore = create((set, get) => ({
  nodes: [],
  edges: [],
  structure: null,
  text: '',
  defaultEdgeType: 'default',
  
  // Actions
  setNodes: (nodes) => set({ nodes }),
  setEdges: (edges) => set({ edges }),
  setStructure: (structure) => set({ structure }),
  setText: (text) => set({ text }),
  setDefaultEdgeType: (type) => set({ defaultEdgeType: type }),
  
  onNodesChange: (changes) => {
    set({
      nodes: applyNodeChanges(changes, get().nodes),
    });
  },
  
  onEdgesChange: (changes) => {
    set({
      edges: applyEdgeChanges(changes, get().edges),
    });
  },
  
  onConnect: (connection) => {
    set({
      edges: addEdge({ ...connection, type: get().defaultEdgeType, animated: true }, get().edges),
    });
  },
  
  addNode: (node) => {
    set({
      nodes: [...get().nodes, node],
    });
  },
  
  deleteNode: (nodeId) => {
    set({
      nodes: get().nodes.filter((n) => n.id !== nodeId),
      edges: get().edges.filter(
        (e) => e.source !== nodeId && e.target !== nodeId
      ),
    });
  },
  
  updateNodeData: (nodeId, data) => {
    set({
      nodes: get().nodes.map((n) => {
        if (n.id === nodeId) {
          return { ...n, data: { ...n.data, ...data } };
        }
        return n;
      }),
    });
  },

  updateNodeStyle: (nodeId, style) => {
    set({
      nodes: get().nodes.map((n) => {
        if (n.id === nodeId) {
          return { ...n, style: { ...n.style, ...style } };
        }
        return n;
      }),
    });
  },
  
  layoutNodes: (direction = 'LR') => {
    const { nodes, edges } = get();
    const layouted = getLayoutedElements(nodes, edges, direction);
    set({ nodes: layouted.nodes, edges: layouted.edges });
  },
}));

export default useMindMapStore;
