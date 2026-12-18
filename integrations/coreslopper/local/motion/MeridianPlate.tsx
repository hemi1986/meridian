import type { MotionComponentProps } from '../../packages/remotion/src/motion/registry';
import { AbsoluteFill, OffthreadVideo, staticFile } from 'remotion';

/**
 * Clean camera plates have a final composition and a baked color transform.
 * Pick a separate lens for vertical if supplied. Never add CSS camera motion.
 * The surrounding sequence controls time. The editor owns the soundtrack.
 */
export function MeridianPlate({ props, width, height }: MotionComponentProps) {
  const file = height > width && props.portrait ? props.portrait : props.clip;
  if (typeof file !== 'string' || !file) {
    throw new Error('MeridianPlate requires motion.local.clip');
  }
  return (
    <AbsoluteFill style={{ backgroundColor: '#000' }}>
      <OffthreadVideo
        src={staticFile(file)}
        muted
        style={{ width: '100%', height: '100%', objectFit: 'contain' }}
      />
    </AbsoluteFill>
  );
}
