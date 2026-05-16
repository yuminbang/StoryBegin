import React, { useCallback, useEffect } from 'react';
import ReactFlow, {
  MiniMap,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  MarkerType,
  Handle,
  Position,
  addEdge
} from 'reactflow';
import 'reactflow/dist/style.css';
import dagre from 'dagre';

const dagreGraph = new dagre.graphlib.Graph();
dagreGraph.setDefaultEdgeLabel(() => ({}));

// Adjust node dimensions for the circular layout
const nodeWidth = 100;
const nodeHeight = 80;

// Change default direction to 'LR' to match Left/Right handles
const getLayoutedElements = (nodes, edges, direction = 'LR') => {
  const isHorizontal = direction === 'LR';
  dagreGraph.setGraph({ rankdir: direction });

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: nodeWidth, height: nodeHeight });
  });

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  nodes.forEach((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    // These props will be passed to CharacterNode component
    node.targetPosition = isHorizontal ? 'left' : 'top';
    node.sourcePosition = isHorizontal ? 'right' : 'bottom';

    node.position = {
      x: nodeWithPosition.x - nodeWidth / 2,
      y: nodeWithPosition.y - nodeHeight / 2,
    };

    return node;
  });

  return { nodes, edges };
};

const CharacterNode = ({ data, sourcePosition, targetPosition }) => {
  return (
    <div className="flex flex-col items-center relative">
       {/* Use passed targetPosition or default to Left */}
       <Handle 
           type="target" 
           position={targetPosition || Position.Left} 
           className="!bg-indigo-500 w-2 h-2 !border-0" 
           style={{ left: -5, top: '50%', transform: 'translateY(-50%)' }}
       />
       
       <div className="w-16 h-16 rounded-full overflow-hidden border-2 border-indigo-500 shadow-md bg-white hover:scale-110 transition-transform cursor-pointer relative group">
          {data.avatar ? (
            <img src={data.avatar} alt={data.label} className="w-full h-full object-cover" />
          ) : (
            <div className="w-full h-full flex items-center justify-center text-indigo-500 text-xl font-bold bg-indigo-50">
               {data.label?.[0]}
            </div>
          )}
          {/* Hover effect overlay */}
          <div className="absolute inset-0 bg-black bg-opacity-0 group-hover:bg-opacity-10 transition-all" />
       </div>
       
       <div className="mt-1 text-center bg-white/80 px-1 rounded-md backdrop-blur-sm z-10">
         <div className="font-bold text-[10px] text-stone-800 whitespace-nowrap leading-tight">{data.label}</div>
         <div className="text-[8px] text-stone-500 leading-tight">{data.role}</div>
       </div>

       {/* Use passed sourcePosition or default to Right */}
       <Handle 
           type="source" 
           position={sourcePosition || Position.Right} 
           className="!bg-indigo-500 w-2 h-2 !border-0"
           style={{ right: -5, top: '50%', transform: 'translateY(-50%)' }}
       />
    </div>
  );
};

const nodeTypes = {
  character: CharacterNode,
};

export default function CharacterGraph({ characters, relationships, onNodeClick, onConnect: onConnectProp, onEdgeDelete }) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);

  useEffect(() => {
    if (!characters || characters.length === 0) {
      setNodes([]);
      setEdges([]);
      return;
    }

    const initialNodes = characters.map(char => ({
      id: char.id,
      type: 'character',
      data: { 
        label: char.name, 
        role: char.role,
        avatar: char.avatar 
      },
      position: { x: 0, y: 0 },
    }));

    const initialEdges = relationships.map(rel => ({
      id: rel.id,
      source: rel.source_character_id,
      target: rel.target_character_id,
      label: rel.relation_type,
      type: 'default', // Bezier curve (curved line)
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: '#78716c'
      },
      animated: false,
      style: { stroke: '#78716c', strokeWidth: 1.5 },
      labelStyle: { fill: '#44403c', fontWeight: 600, fontSize: 10, background: 'white', padding: 2 }
    }));

    const { nodes: layoutedNodes, edges: layoutedEdges } = getLayoutedElements(
      initialNodes,
      initialEdges,
      'LR' // Force Left-to-Right layout
    );

    setNodes(layoutedNodes);
    setEdges(layoutedEdges);
  }, [characters, relationships, setNodes, setEdges]);

  const handleNodeClick = useCallback((event, node) => {
      if (onNodeClick) onNodeClick(node.id);
  }, [onNodeClick]);

  const onConnect = useCallback((params) => {
      if (onConnectProp) {
          onConnectProp(params);
      }
  }, [onConnectProp]);

  const onEdgesDelete = useCallback((edgesToDelete) => {
      if (onEdgeDelete) {
          edgesToDelete.forEach(edge => {
              onEdgeDelete(edge.id);
          });
      }
  }, [onEdgeDelete]);

  return (
    <div className="w-full h-[600px] border border-stone-200 rounded-lg bg-stone-50">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={handleNodeClick}
        onConnect={onConnect}
        onEdgesDelete={onEdgesDelete}
        nodeTypes={nodeTypes}
        fitView
        defaultEdgeOptions={{ type: 'default' }} // Default to curved lines
      >
        <Controls />
        <MiniMap 
            nodeColor="#6366f1" 
            maskColor="rgba(240, 240, 240, 0.6)"
        />
        <Background variant="dots" gap={12} size={1} />
      </ReactFlow>
    </div>
  );
}
