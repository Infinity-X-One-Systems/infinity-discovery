'use client';

import { useEffect, useRef } from 'react';
import * as d3 from 'd3';
import { TimelineEvent } from '@/lib/types';

interface TimelineChartProps {
  events: TimelineEvent[];
}

const SEVERITY_COLORS: Record<string, string> = {
  critical: '#ef4444',
  high: '#f97316',
  medium: '#f59e0b',
  low: '#10b981',
};

const CATEGORY_COLORS: Record<string, string> = {
  regulatory: '#8b5cf6',
  financial: '#3b82f6',
  corporate: '#0d9488',
  internal: '#6b7280',
};

export default function TimelineChart({ events }: TimelineChartProps) {
  const ref = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!ref.current || events.length === 0) return;

    const svg = d3.select(ref.current);
    svg.selectAll('*').remove();

    const width = ref.current.clientWidth || 700;
    const height = 220;
    const marginLeft = 16;
    const marginRight = 16;
    const marginTop = 30;
    const marginBottom = 40;
    const innerW = width - marginLeft - marginRight;

    svg.attr('viewBox', `0 0 ${width} ${height}`);

    const g = svg.append('g').attr('transform', `translate(${marginLeft},${marginTop})`);

    const dates = events.map((e) => new Date(e.date));
    const xScale = d3
      .scaleTime()
      .domain([d3.min(dates) as Date, d3.max(dates) as Date])
      .range([0, innerW]);

    // Axis
    const xAxis = d3
      .axisBottom(xScale)
      .ticks(6)
      .tickFormat(d3.timeFormat('%b %Y') as (value: Date | d3.NumberValue) => string);

    g.append('g')
      .attr('transform', `translate(0,${height - marginTop - marginBottom})`)
      .call(xAxis)
      .call((axis) => {
        axis.select('.domain').attr('stroke', '#1e3a5f');
        axis.selectAll('.tick line').attr('stroke', '#1e3a5f');
        axis.selectAll('.tick text').attr('fill', '#9ca3af').attr('font-size', 10);
      });

    // Center line
    g.append('line')
      .attr('x1', 0)
      .attr('x2', innerW)
      .attr('y1', (height - marginTop - marginBottom) / 2)
      .attr('y2', (height - marginTop - marginBottom) / 2)
      .attr('stroke', '#1e3a5f')
      .attr('stroke-width', 1.5);

    const midY = (height - marginTop - marginBottom) / 2;

    // Events
    events.forEach((event, i) => {
      const x = xScale(new Date(event.date));
      const above = i % 2 === 0;
      const yTarget = above ? midY - 55 : midY + 20;
      const color = SEVERITY_COLORS[event.severity] ?? '#6b7280';
      const catColor = CATEGORY_COLORS[event.category] ?? '#6b7280';

      // Stem
      g.append('line')
        .attr('x1', x)
        .attr('x2', x)
        .attr('y1', midY)
        .attr('y2', yTarget + (above ? 16 : 0))
        .attr('stroke', color)
        .attr('stroke-width', 1)
        .attr('stroke-opacity', 0.5)
        .attr('stroke-dasharray', '3,3');

      // Dot on line
      g.append('circle')
        .attr('cx', x)
        .attr('cy', midY)
        .attr('r', 5)
        .attr('fill', color)
        .attr('stroke', '#0a0e1a')
        .attr('stroke-width', 2)
        .style('cursor', 'pointer')
        .append('title')
        .text(`${event.date}: ${event.event}`);

      // Label box
      const label = g.append('g').attr('transform', `translate(${x},${yTarget})`);

      const textEl = label
        .append('text')
        .text(
          event.event.length > 30 ? event.event.slice(0, 28) + '…' : event.event,
        )
        .attr('text-anchor', 'middle')
        .attr('font-size', 9)
        .attr('fill', '#e5e7eb');

      const bbox = (textEl.node() as SVGTextElement)?.getBBox() ?? { width: 80, height: 10 };

      label
        .insert('rect', 'text')
        .attr('x', -bbox.width / 2 - 5)
        .attr('y', -10)
        .attr('width', bbox.width + 10)
        .attr('height', 16)
        .attr('rx', 3)
        .attr('fill', catColor)
        .attr('fill-opacity', 0.25)
        .attr('stroke', catColor)
        .attr('stroke-opacity', 0.4)
        .attr('stroke-width', 0.5);
    });
  }, [events]);

  return (
    <div className="w-full overflow-x-auto">
      <svg ref={ref} className="w-full" style={{ minWidth: 500, height: 220 }} />
      {/* Legend */}
      <div className="flex flex-wrap gap-4 mt-2 px-1">
        {Object.entries(CATEGORY_COLORS).map(([cat, color]) => (
          <div key={cat} className="flex items-center gap-1.5 text-xs text-gray-500">
            <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: color, opacity: 0.7 }} />
            <span className="capitalize">{cat}</span>
          </div>
        ))}
        <span className="text-gray-600 mx-1">·</span>
        {Object.entries(SEVERITY_COLORS).map(([sev, color]) => (
          <div key={sev} className="flex items-center gap-1.5 text-xs text-gray-500">
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
            <span className="capitalize">{sev}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
