export default function Card({ children, className = '', hover, glass, ...props }) {
  return <div className={'card ' + className} {...props}>{children}</div>
}
