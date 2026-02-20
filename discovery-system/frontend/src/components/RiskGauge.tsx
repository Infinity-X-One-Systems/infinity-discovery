interface RiskGaugeProps {
  score: number; // 0-100
  size?: number;
}

export default function RiskGauge({ score, size = 160 }: RiskGaugeProps) {
  const cx = size / 2;
  const cy = size / 2;
  const radius = size * 0.38;
  const strokeWidth = size * 0.08;

  // Arc from -210deg to 30deg (240deg sweep, bottom-oriented semicircle)
  const startAngle = -210;
  const endAngle = 30;
  const totalDegrees = endAngle - startAngle;

  const toRad = (deg: number) => (deg * Math.PI) / 180;

  const arcPath = (fromDeg: number, toDeg: number) => {
    const x1 = cx + radius * Math.cos(toRad(fromDeg));
    const y1 = cy + radius * Math.sin(toRad(fromDeg));
    const x2 = cx + radius * Math.cos(toRad(toDeg));
    const y2 = cy + radius * Math.sin(toRad(toDeg));
    const large = toDeg - fromDeg > 180 ? 1 : 0;
    return `M ${x1} ${y1} A ${radius} ${radius} 0 ${large} 1 ${x2} ${y2}`;
  };

  const scoreAngle = startAngle + (score / 100) * totalDegrees;
  const scorePath = arcPath(startAngle, scoreAngle);
  const trackPath = arcPath(startAngle, endAngle);

  // Needle
  const needleAngle = scoreAngle;
  const needleLen = radius * 0.75;
  const nx = cx + needleLen * Math.cos(toRad(needleAngle));
  const ny = cy + needleLen * Math.sin(toRad(needleAngle));

  const riskColor =
    score >= 70
      ? '#ef4444'
      : score >= 40
      ? '#f97316'
      : score >= 20
      ? '#f59e0b'
      : '#10b981';

  const riskLabel =
    score >= 70 ? 'HIGH' : score >= 40 ? 'MEDIUM' : score >= 20 ? 'LOW' : 'MINIMAL';

  return (
    <div className="flex flex-col items-center">
      <svg width={size} height={size * 0.7} viewBox={`0 0 ${size} ${size * 0.7}`}>
        {/* Track */}
        <path
          d={trackPath}
          fill="none"
          stroke="#1f2d42"
          strokeWidth={strokeWidth}
          strokeLinecap="round"
        />
        {/* Score arc */}
        <path
          d={scorePath}
          fill="none"
          stroke={riskColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          style={{ filter: `drop-shadow(0 0 6px ${riskColor}80)` }}
        />
        {/* Needle */}
        <line
          x1={cx}
          y1={cy}
          x2={nx}
          y2={ny}
          stroke={riskColor}
          strokeWidth={strokeWidth * 0.3}
          strokeLinecap="round"
        />
        {/* Center dot */}
        <circle cx={cx} cy={cy} r={strokeWidth * 0.4} fill={riskColor} />
        {/* Score text */}
        <text
          x={cx}
          y={cy + size * 0.15}
          textAnchor="middle"
          fill="white"
          fontSize={size * 0.18}
          fontWeight="bold"
          fontFamily="monospace"
        >
          {score}
        </text>
        {/* Min/Max labels */}
        <text x={size * 0.08} y={size * 0.65} fill="#4b5563" fontSize={size * 0.08} fontFamily="sans-serif">0</text>
        <text x={size * 0.84} y={size * 0.65} fill="#4b5563" fontSize={size * 0.08} fontFamily="sans-serif">100</text>
      </svg>
      <span
        className="text-xs font-bold tracking-widest px-3 py-1 rounded-full mt-1"
        style={{ color: riskColor, backgroundColor: `${riskColor}20`, border: `1px solid ${riskColor}40` }}
      >
        {riskLabel} RISK
      </span>
    </div>
  );
}
