interface VideoPlayerProps {
  src: string
}

export function VideoPlayer({ src }: VideoPlayerProps) {
  return (
    <video
      controls
      src={src}
      style={{ width: '100%', borderRadius: 12 }}
    >
      Your browser does not support the video tag.
    </video>
  )
}
