import { Color, MeshPhysicalMaterial } from 'three'

/** Cores: orange once a price went up, green once it came down. */
export const RAISED = new Color('#ec6a3f')
export const CUT = new Color('#2fb894')
export const SAME = new Color('#c3cdf2')

export const createGlass = (options) =>
  new MeshPhysicalMaterial({
    transmission: 1,
    thickness: 0.35,
    ior: 1.18,
    roughness: 0.06,
    attenuationColor: '#8fa3ff',
    attenuationDistance: 2.4,
    envMapIntensity: 1.3,
    ...options,
  })
