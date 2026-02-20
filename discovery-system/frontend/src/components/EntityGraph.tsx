'use client';

import {
  useEffect,
  useRef,
  useImperativeHandle,
  forwardRef,
  useCallback,
} from 'react';
import * as d3 from 'd3';
import { GraphData, GraphNode, GraphEdge } from '@/lib/types';

interface EntityGraphProps {
  data: GraphData;
  onNodeClick?: (node: GraphNode) => void;
}

const NODE_COLORS: Record<string, string> = {
  person: '#8b5cf6',
  company: '#3b82f6',
  organization: '#0d9488',
  topic: '#f59e0b',
};

const EntityGraph = forwardRef<
  { zoomIn: () => void; zoomOut: () => void; reset: () => void },
  EntityGraphProps
>(({ data, onNodeClick }, ref) => {
  const svgRef = useRef<SVGSVGElement>(null);
  const zoomRef = useRef<d3.ZoomBehavior<SVGSVGElement, unknown> | null>(null);
  const gRef = useRef<d3.Selection<SVGGElement, unknown, null, undefined> | null>(null);

  const zoomIn = useCallback(() => {
    if (svgRef.current && zoomRef.current) {
      d3.select(svgRef.current).transition().call(zoomRef.current.scaleBy, 1.4);
    }
  }, []);

  const zoomOut = useCallback(() => {
    if (svgRef.current && zoomRef.current) {
      d3.select(svgRef.current).transition().call(zoomRef.current.scaleBy, 0.7);
    }
  }, []);

  const reset = useCallback(() => {
    if (svgRef.current && zoomRef.current) {
      d3.select(svgRef.current).transition().call(zoomRef.current.transform, d3.zoomIdentity);
    }
  }, []);

  useImperativeHandle(ref, () => ({ zoomIn, zoomOut, reset }), [zoomIn, zoomOut, reset]);

  useEffect(() => {
    if (!svgRef.current || data.nodes.length === 0) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll('*').remove();

    const rect = svgRef.current.getBoundingClientRect();
    const width = rect.width || 600;
    const height = rect.height || 500;

    const g = svg.append('g');
    gRef.current = g;

    // Zoom
    const zoom = d3
      .zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.2, 4])
      .on('zoom', (event) => {
        g.attr('transform', event.transform);
      });
    zoomRef.current = zoom;
    svg.call(zoom);

    // Arrow markers
    svg
      .append('defs')
      .append('marker')
      .attr('id', 'arrow')
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 22)
      .attr('refY', 0)
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .attr('orient', 'auto')
      .append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', '#1e3a5f');

    // Deep copy nodes/links for simulation
    type SimNode = d3.SimulationNodeDatum & GraphNode;
    type SimLink = d3.SimulationLinkDatum<SimNode> & { label?: string; weight?: number };

    const nodes: SimNode[] = data.nodes.map((n) => ({ ...n }));
    const nodeById = new Map(nodes.map((n) => [n.id, n]));

    const links: SimLink[] = data.edges
      .map((e) => ({
        source: nodeById.get(e.source) ?? e.source,
        target: nodeById.get(e.target) ?? e.target,
        label: e.label,
        weight: e.weight ?? 1,
      }))
      .filter((e) => typeof e.source === 'object' && typeof e.target === 'object');

    // Simulation
    const simulation = d3
      .forceSimulation<SimNode>(nodes)
      .force(
        'link',
        d3
          .forceLink<SimNode, SimLink>(links)
          .id((d) => d.id)
          .distance((d) => 100 / (d.weight ?? 1) + 60),
      )
      .force('charge', d3.forceManyBody().strength(-260))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collision', d3.forceCollide().radius((d) => (d as SimNode).size + 10));

    // Links
    const link = g
      .append('g')
      .selectAll('line')
      .data(links)
      .join('line')
      .attr('stroke', '#1e3a5f')
      .attr('stroke-width', (d) => (d.weight ?? 1) * 1.5)
      .attr('stroke-opacity', 0.6)
      .attr('marker-end', 'url(#arrow)');

    // Link labels
    const linkLabel = g
      .append('g')
      .selectAll('text')
      .data(links)
      .join('text')
      .text((d) => d.label ?? '')
      .attr('font-size', 9)
      .attr('fill', '#4b5563')
      .attr('text-anchor', 'middle');

    // Nodes group
    const node = g
      .append('g')
      .selectAll<SVGGElement, SimNode>('g')
      .data(nodes)
      .join('g')
      .style('cursor', 'pointer')
      .call(
        d3
          .drag<SVGGElement, SimNode>()
          .on('start', (event, d) => {
            if (!event.active) simulation.alphaTarget(0.3).restart();
            d.fx = d.x;
            d.fy = d.y;
          })
          .on('drag', (event, d) => {
            d.fx = event.x;
            d.fy = event.y;
          })
          .on('end', (event, d) => {
            if (!event.active) simulation.alphaTarget(0);
            d.fx = null;
            d.fy = null;
          }),
      )
      .on('click', (_event, d) => {
        onNodeClick?.(d);
      });

    // Risk-colored outer ring
    node
      .append('circle')
      .attr('r', (d) => d.size + 4)
      .attr('fill', 'none')
      .attr('stroke', (d) =>
        d.riskScore >= 70 ? '#ef4444' : d.riskScore >= 40 ? '#f97316' : '#10b981',
      )
      .attr('stroke-width', 1.5)
      .attr('stroke-opacity', 0.5);

    // Node circle
    node
      .append('circle')
      .attr('r', (d) => d.size)
      .attr('fill', (d) => NODE_COLORS[d.type] ?? '#6b7280')
      .attr('fill-opacity', 0.85)
      .attr('stroke', (d) => NODE_COLORS[d.type] ?? '#6b7280')
      .attr('stroke-width', 2);

    // Node labels
    node
      .append('text')
      .text((d) => d.label)
      .attr('text-anchor', 'middle')
      .attr('dy', (d) => d.size + 14)
      .attr('font-size', 10)
      .attr('fill', '#d1d5db')
      .attr('pointer-events', 'none');

    // Hover tooltip
    node
      .append('title')
      .text((d) => `${d.label}\nType: ${d.type}\nRisk: ${d.riskScore}/100`);

    // Tick
    simulation.on('tick', () => {
      link
        .attr('x1', (d) => (d.source as SimNode).x ?? 0)
        .attr('y1', (d) => (d.source as SimNode).y ?? 0)
        .attr('x2', (d) => (d.target as SimNode).x ?? 0)
        .attr('y2', (d) => (d.target as SimNode).y ?? 0);

      linkLabel
        .attr('x', (d) => (((d.source as SimNode).x ?? 0) + ((d.target as SimNode).x ?? 0)) / 2)
        .attr('y', (d) => (((d.source as SimNode).y ?? 0) + ((d.target as SimNode).y ?? 0)) / 2);

      node.attr('transform', (d) => `translate(${d.x ?? 0},${d.y ?? 0})`);
    });

    return () => {
      simulation.stop();
    };
  }, [data, onNodeClick]);

  return (
    <svg
      ref={svgRef}
      className="w-full h-full bg-discovery-navy rounded-xl"
      style={{ cursor: 'grab' }}
    />
  );
});

EntityGraph.displayName = 'EntityGraph';
export default EntityGraph;
