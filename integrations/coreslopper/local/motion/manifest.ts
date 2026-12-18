import { defineMotionManifest } from '@coreslopper/core/browser';
import { z } from 'zod';

const path = z.string().regex(/^assets\/footage\/[a-zA-Z0-9][a-zA-Z0-9._-]*\.mp4$/);

export const meridianPlate = {
  props: z.object({ clip: path, portrait: path.optional() }),
  assets: ['clip', 'portrait'],
};

export default defineMotionManifest({ MeridianPlate: meridianPlate });
