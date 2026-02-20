'use client';

import { useEffect, useRef, useState } from 'react';
import { ZoomIn, ZoomOut, RotateCcw, Info } from 'lucide-react';
import EntityGraph from '@/components/EntityGraph';
import { getKnowledgeGraph } from '@/lib/api';
import { GraphData, GraphNode } from '@/lib/types';

const MOCK_GRAPH: GraphData = {
  nodes: [
    { id: 'elon', label: 'Elon Musk', type: 'person', riskScore: 72, size: 20 },
    { id: 'tesla', label: 'Tesla Inc.', type: 'company', riskScore: 45, size: 16 },
    { id: 'spacex', label: 'SpaceX', type: 'company', riskScore: 30, size: 16 },
    { id: 'xcorp', label: 'X Corp', type: 'company', riskScore: 55, size: 14 },
    { id: 'stellar', label: 'StellarPath LLC', type: 'company', riskScore: 88, size: 10 },
    { id: 'nexus', label: 'Nexus Orbital', type: 'company', riskScore: 82, size: 10 },
    { id: 'sec', label: 'SEC', type: 'organization', riskScore: 10, size: 12 },
    { id: 'sam', label: 'Sam Altman', type: 'person', riskScore: 40, size: 16 },
    { id: 'openai', label: 'OpenAI', type: 'company', riskScore: 35, size: 16 },
    { id: 'msft', label: 'Microsoft', type: 'company', riskScore: 20, size: 14 },
    { id: 'sequoia', label: 'Sequoia Capital', type: 'company', riskScore: 22, size: 14 },
    { id: 'yc', label: 'Y Combinator', type: 'organization', riskScore: 15, size: 12 },
    { id: 'ftx', label: 'FTX', type: 'company', riskScore: 98, size: 14 },
    { id: 'sbf', label: 'Sam Bankman-Fried', type: 'person', riskScore: 99, size: 16 },
    { id: 'binance', label: 'Binance', type: 'company', riskScore: 75, size: 14 },
    { id: 'ai_topic', label: 'Artificial Intelligence', type: 'topic', riskScore: 10, size: 18 },
    { id: 'crypto_topic', label: 'Cryptocurrency', type: 'topic', riskScore: 60, size: 16 },
  ],
  edges: [
    { source: 'elon', target: 'tesla', label: 'CEO', weight: 3 },
    { source: 'elon', target: 'spacex', label: 'CEO', weight: 3 },
    { source: 'elon', target: 'xcorp', label: 'Owner', weight: 3 },
    { source: 'elon', target: 'stellar', label: 'Beneficial Owner', weight: 2 },
    { source: 'elon', target: 'nexus', label: 'Director', weight: 2 },
    { source: 'tesla', target: 'sec', label: 'Under Investigation', weight: 2 },
    { source: 'stellar', target: 'sec', label: 'Under Review', weight: 1 },
    { source: 'sam', target: 'openai', label: 'CEO', weight: 3 },
    { source: 'sam', target: 'yc', label: 'Former President', weight: 2 },
    { source: 'openai', target: 'msft', label: 'Partnership', weight: 2 },
    { source: 'openai', target: 'sequoia', label: 'Investor', weight: 1 },
    { source: 'openai', target: 'ai_topic', label: 'Domain', weight: 1 },
    { source: 'sbf', target: 'ftx', label: 'Founder/CEO', weight: 3 },
    { source: 'ftx', target: 'binance', label: 'Competitor', weight: 1 },
    { source: 'ftx', target: 'sequoia', label: 'Investor', weight: 2 },
    { source: 'ftx', target: 'crypto_topic', label: 'Domain', weight: 1 },
    { source: 'sbf', target: 'crypto_topic', label: 'Domain', weight: 1 },
    { source: 'elon', target: 'crypto_topic', label: 'Promoter', weight: 1 },
    { source: 'elon', target: 'ai_topic', label: 'Investor', weight: 1 },
    { source: 'sam', target: 'sequoia', label: 'Portfolio', weight: 1 },
  ],
};

export default function GraphPage() {
  const [graphData, setGraphData] = useState<GraphData>(MOCK_GRAPH);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [filterType, setFilterType] = useState<string>('all');
  const graphRef = useRef<{ zoomIn: () => void; zoomOut: () => void; reset: () => void } | null>(null);

  useEffect(() => {
    getKnowledgeGraph()
      .then((data) => { if (data.nodes.length > 0) setGraphData(data); })
      .catch(() => {});
  }, []);

  const nodeTypes = ['all', 'person', 'company', 'organization', 'topic'];

  const filteredGraph: GraphData =
    filterType === 'all'
      ? graphData
      : {
          nodes: graphData.nodes.filter((n) => n.type === filterType),
          edges: graphData.edges.filter((e) =>
            graphData.nodes
              .filter((n) => n.type === filterType)
              .some((n) => n.id === e.source || n.id === e.target),
          ),
        };

  return (
    <div className="max-w-full space-y-4">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="section-title">Knowledge Graph</h1>
          <p className="section-subtitle">
            Force-directed visualization of entity relationships — {graphData.nodes.length} nodes,{' '}
            {graphData.edges.length} edges
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => graphRef.current?.zoomIn()} className="btn-secondary py-1.5 px-3">
            <ZoomIn size={14} />
          </button>
          <button onClick={() => graphRef.current?.zoomOut()} className="btn-secondary py-1.5 px-3">
            <ZoomOut size={14} />
          </button>
          <button onClick={() => graphRef.current?.reset()} className="btn-secondary py-1.5 px-3">
            <RotateCcw size={14} />
          </button>
        </div>
      </div>

      {/* Filter by node type */}
      <div className="flex gap-2 flex-wrap">
        {nodeTypes.map((t) => (
          <button
            key={t}
            onClick={() => setFilterType(t)}
            className={`px-3 py-1 rounded-full text-xs font-medium capitalize transition-all ${
              filterType === t
                ? 'bg-discovery-purple-light text-white'
                : 'bg-discovery-muted text-gray-400 hover:text-gray-200 border border-discovery-border'
            }`}
          >
            {t}
            {t !== 'all' && (
              <span className="ml-1 opacity-60">
                ({graphData.nodes.filter((n) => n.type === t).length})
              </span>
            )}
          </button>
        ))}
      </div>

      <div className="flex gap-4">
        {/* Graph */}
        <div className="flex-1 card p-0 overflow-hidden" style={{ height: 560 }}>
          <EntityGraph
            data={filteredGraph}
            onNodeClick={setSelectedNode}
            ref={graphRef}
          />
        </div>

        {/* Node detail panel */}
        {selectedNode ? (
          <div className="w-64 card space-y-4 flex-shrink-0">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <Info size={14} className="text-discovery-blue-bright" />
              Node Details
            </h3>
            <div className="space-y-2 text-sm">
              <div>
                <p className="text-gray-500 text-xs">Name</p>
                <p className="text-white font-medium">{selectedNode.label}</p>
              </div>
              <div>
                <p className="text-gray-500 text-xs">Type</p>
                <span className={`badge badge-${selectedNode.type === 'person' ? 'purple' : selectedNode.type === 'company' ? 'blue' : 'green'} capitalize`}>
                  {selectedNode.type}
                </span>
              </div>
              <div>
                <p className="text-gray-500 text-xs mb-1">Risk Score</p>
                <div className="flex items-center gap-2">
                  <div className="flex-1 bg-discovery-muted rounded-full h-2">
                    <div
                      className={`h-2 rounded-full ${
                        selectedNode.riskScore >= 70
                          ? 'bg-red-500'
                          : selectedNode.riskScore >= 40
                          ? 'bg-amber-500'
                          : 'bg-emerald-500'
                      }`}
                      style={{ width: `${selectedNode.riskScore}%` }}
                    />
                  </div>
                  <span className="text-xs font-mono text-gray-300">
                    {selectedNode.riskScore}
                  </span>
                </div>
              </div>
              <div>
                <p className="text-gray-500 text-xs">Connections</p>
                <p className="text-gray-300">
                  {graphData.edges.filter(
                    (e) => e.source === selectedNode.id || e.target === selectedNode.id,
                  ).length}{' '}
                  edges
                </p>
              </div>
            </div>
            <button
              className="text-xs text-gray-500 hover:text-gray-300"
              onClick={() => setSelectedNode(null)}
            >
              Dismiss
            </button>
          </div>
        ) : (
          <div className="w-64 card flex-shrink-0 flex items-center justify-center text-center text-gray-500 text-sm">
            <div>
              <Info size={24} className="mx-auto mb-2 opacity-30" />
              Click a node to see details
            </div>
          </div>
        )}
      </div>

      {/* Legend */}
      <div className="card flex flex-wrap gap-6">
        <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider self-center">
          Legend
        </p>
        {[
          { color: 'bg-discovery-purple-bright', label: 'Person' },
          { color: 'bg-discovery-blue-bright', label: 'Company' },
          { color: 'bg-discovery-teal', label: 'Organization' },
          { color: 'bg-discovery-gold-bright', label: 'Topic' },
        ].map(({ color, label }) => (
          <div key={label} className="flex items-center gap-2 text-xs text-gray-400">
            <span className={`w-3 h-3 rounded-full ${color}`} />
            {label}
          </div>
        ))}
        <div className="border-l border-discovery-border pl-6 flex flex-wrap gap-4">
          {[
            { color: 'bg-red-500', label: 'High risk (70+)' },
            { color: 'bg-amber-500', label: 'Medium risk (40-70)' },
            { color: 'bg-emerald-500', label: 'Low risk (<40)' },
          ].map(({ color, label }) => (
            <div key={label} className="flex items-center gap-2 text-xs text-gray-400">
              <span className={`w-3 h-3 rounded-full ${color}`} />
              {label}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
