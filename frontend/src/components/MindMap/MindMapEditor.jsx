import React, { useCallback, useMemo } from 'react';
import ReactFlow, {
    ReactFlowProvider,
    Controls,
    Background,
    ConnectionMode,
    useReactFlow
} from 'reactflow';
import 'reactflow/dist/style.css';
import useMindMapStore from '../../stores/mindMapStore';
import GenericNode from './Nodes/GenericNode';
import Toolbar from './Toolbar';

const nodeTypes = {
    root: (props) => <GenericNode {...props} type="root" />,
    chapter: (props) => <GenericNode {...props} type="chapter" />,
    section: (props) => <GenericNode {...props} type="section" />,
    scene: (props) => <GenericNode {...props} type="scene" />,
    character: (props) => <GenericNode {...props} type="character" />,
    event: (props) => <GenericNode {...props} type="event" />,
    note: (props) => <GenericNode {...props} type="note" />,
    custom: (props) => <GenericNode {...props} type={props.data.type || 'section'} />, // Fallback
};

const EditorCanvas = ({ onSave, isSaving }) => {
    const { 
        nodes, 
        edges, 
        onNodesChange, 
        onEdgesChange, 
        onConnect,
        addNode
    } = useMindMapStore();
    
    const { screenToFlowPosition } = useReactFlow();

    const onPaneContextMenu = useCallback(
        (event) => {
            event.preventDefault();
            const position = screenToFlowPosition({
                x: event.clientX,
                y: event.clientY,
            });

            const id = `node-${Date.now()}`;
            // Default right click creates a section/generic node
            addNode({
                id,
                type: 'section',
                data: { label: '新节点', type: 'section' },
                position,
            });
        },
        [screenToFlowPosition, addNode]
    );

    return (
        <div className="w-full h-full relative bg-gray-50">
            <Toolbar onSave={onSave} isSaving={isSaving} />
            <ReactFlow
                nodes={nodes}
                edges={edges}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                onConnect={onConnect}
                nodeTypes={nodeTypes}
                connectionMode={ConnectionMode.Loose}
                onPaneContextMenu={onPaneContextMenu}
                fitView
                minZoom={0.1}
                maxZoom={4}
                defaultEdgeOptions={{
                    type: 'default', // Bezier curve
                    animated: true,
                    style: { stroke: '#94a3b8', strokeWidth: 2 },
                }}
            >
                <Background color="#cbd5e1" gap={20} size={1} />
                <Controls showInteractive={false} className="!bottom-4 !left-4" />
            </ReactFlow>
        </div>
    );
};

const MindMapEditor = ({ onSave, isSaving }) => {
    return (
        <ReactFlowProvider>
            <EditorCanvas onSave={onSave} isSaving={isSaving} />
        </ReactFlowProvider>
    );
};

export default MindMapEditor;
