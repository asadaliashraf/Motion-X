import { motion } from 'framer-motion'

interface MetricCardProps {
  label: string
  value: string | number
  icon?: React.ReactNode
  color?: string
  subtitle?: string
}

export function MetricCard({ label, value, icon, color = '#3b82f6', subtitle }: MetricCardProps) {
  return (
    <div className="glass-card text-center" style={{ padding: '20px' }}>
      {icon && <div style={{ color, marginBottom: 8, fontSize: 24 }}>{icon}</div>}
      <motion.div
        initial={{ scale: 0.5, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: 'spring', stiffness: 200, delay: 0.1 }}
        style={{ fontSize: 28, fontWeight: 700, color }}
      >
        {value}
      </motion.div>
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>{label}</div>
      {subtitle && <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>{subtitle}</div>}
    </div>
  )
}
