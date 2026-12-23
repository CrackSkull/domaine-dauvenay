import { useEffect } from 'react';
import { useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import * as THREE from 'three';

const BOTTLE_MODEL_PATH = '/models/bottle-2013-label-v1_2.glb';

interface GlassOpticalPreset {
  readonly cacheKey: string;
  readonly materialName: string;
  readonly color: string;
  readonly transmission: number;
  readonly ior: number;
  readonly baseThickness: number;
  readonly attenuationColor: string;
  readonly attenuationDistance: number;
  readonly clearcoat: number;
  readonly clearcoatRoughness: number;
  /** Physical Burgundy optical path profile parameters (metres & multipliers). */
  readonly baseRangeMin: number;
  readonly baseRangeMax: number;
  readonly baseBoost: number;
  readonly basePower: number;
  readonly bodyPathScale: number;
  readonly neckPathScale: number;
  readonly neckRangeMin: number;
  readonly neckRangeMax: number;
  /**
   * Optional curved-shell grazing-angle path multiplier (Stage M2.1+).
   * Models the longer tangential optical path through a hollow cylindrical glass
   * wall near the silhouette: `edgeScale = 1 + edgeBoost * pow(1 - |N·V|, edgePower)`.
   * Set `edgeBoost = 0` on legacy presets to preserve identical behavior.
   */
  readonly edgeBoost: number;
  readonly edgePower: number;
}

interface WineOpticalPreset {
  readonly cacheKey: string;
  readonly materialName: string;
  readonly lowerColor: string;
  readonly upperColor: string;
  readonly gradMinY: number;
  readonly gradMaxY: number;
  readonly gradPower: number;
  readonly roughness: number;
  readonly metalness: number;
  readonly ior: number;
  readonly specularIntensity: number;
}

interface LabelCalibrationPreset {
  readonly materialName: string;
  /** Preserves original label-master.png warm ivory & charcoal ink untouched. */
  readonly color: string;
  /** Multiplies embedded bottle_paper_v2_rough_1k map (0.84..0.94 matte cotton range). */
  readonly roughness: number;
  /** Matches Cycles Specular IOR Level (0.12) to prevent directional glare washout. */
  readonly specularIntensity: number;
  /** Clamps GLTF KHR_materials_sheen (default 1.0) back to Cycles Sheen Weight (0.08). */
  readonly sheen: number;
  readonly sheenColor: string;
  readonly sheenRoughness: number;
  /** Restrained cotton-fibre relief without embossed appearance under direct sun. */
  readonly normalScale: number;
  readonly envMapIntensity: number;
  readonly maxAnisotropy: number;
}

interface WaxCalibrationPreset {
  readonly materialName: string;
  /** Preserves embedded bottle_wax_v2_albedo_1k muted golden-ochre colour untouched. */
  readonly color: string;
  /** Multiplies embedded bottle_wax_v2_rough_1k (0.34..0.54) -> ~0.32..0.51 satin wax range. */
  readonly roughness: number;
  readonly metalness: number;
  /** Physical beeswax / sealing-wax IOR (softer Fresnel than 1.50 plastic). */
  readonly ior: number;
  readonly specularIntensity: number;
  readonly specularColor: string;
  /** Soft broad satin lobe communicating rounded wax thickness without plastic gloss. */
  readonly clearcoat: number;
  readonly clearcoatRoughness: number;
  /** Warm edge-wrap sheen approximating Cycles 0.10 subsurface scattering on curved wax. */
  readonly sheen: number;
  readonly sheenColor: string;
  readonly sheenRoughness: number;
  readonly normalScale: number;
  readonly envMapIntensity: number;
  readonly maxAnisotropy: number;
}

/**
 * Preserved Stage A.1 optical preset (versioned rollback point).
 */
const STAGE_A1_GLASS: GlassOpticalPreset = {
  cacheKey: 'dauvenay-glass-thickness-a1',
  materialName: 'MAT_DAuvenay_Glass_OliveAmber_RT_StageA1',
  color: '#ebe6cf',
  transmission: 0.97,
  ior: 1.52,
  baseThickness: 0.028,
  attenuationColor: '#a89a38',
  attenuationDistance: 0.068,
  clearcoat: 0.16,
  clearcoatRoughness: 0.02,
  baseRangeMin: 0.005,
  baseRangeMax: 0.065,
  baseBoost: 1.25,
  basePower: 1.0,
  bodyPathScale: 1.35,
  neckPathScale: 0.35,
  neckRangeMin: 0.125,
  neckRangeMax: 0.245,
  edgeBoost: 0.0,
  edgePower: 1.0,
};

const STAGE_A1_WINE: WineOpticalPreset = {
  cacheKey: 'dauvenay-wine-depth-a1',
  materialName: 'MAT_DAuvenay_WineLiquid_RT_StageA1',
  lowerColor: '#5c4d14',
  upperColor: '#b59e38',
  gradMinY: 0.045,
  gradMaxY: 0.228,
  gradPower: 1.0,
  roughness: 0.14,
  metalness: 0.0,
  ior: 1.335,
  specularIntensity: 0.7,
};

/**
 * Locked Stage A.2 reference-calibrated vertical optical preset.
 */
const STAGE_A2_GLASS: GlassOpticalPreset = {
  cacheKey: 'dauvenay-glass-thickness-a2',
  materialName: 'MAT_DAuvenay_Glass_OliveAmber_RT_StageA2',
  color: '#e6e0c6',
  transmission: 0.96,
  ior: 1.52,
  baseThickness: 0.028,
  attenuationColor: '#968728',
  attenuationDistance: 0.042,
  clearcoat: 0.18,
  clearcoatRoughness: 0.02,
  baseRangeMin: 0.0,
  baseRangeMax: 0.095,
  baseBoost: 3.4,
  basePower: 1.6,
  bodyPathScale: 1.85,
  neckPathScale: 0.32,
  neckRangeMin: 0.085,
  neckRangeMax: 0.242,
  edgeBoost: 0.0,
  edgePower: 1.0,
};

const STAGE_A2_WINE: WineOpticalPreset = {
  cacheKey: 'dauvenay-wine-depth-a2',
  materialName: 'MAT_DAuvenay_WineLiquid_RT_StageA2',
  lowerColor: '#261f08',
  upperColor: '#a8912c',
  gradMinY: 0.04,
  gradMaxY: 0.228,
  gradPower: 1.45,
  roughness: 0.16,
  metalness: 0.0,
  ior: 1.335,
  specularIntensity: 0.65,
};

/**
 * Experimental Stage G1.1 optical preset (Sotheby's three-bottle boundary calibration).
 * Local mesh-space Y coordinates verified in metres (base = 0.0000 m, label top = 0.1000 m,
 * wine meniscus = 0.2305 m / 77.8% H, capsule top = 0.2963 m):
 *   - Preserves deep dark olive-brown base/punt (Y = 0.000..0.095 m) and lower band
 *     immediately above the label (Y = 0.100..0.135 m / 34%..46% H).
 *   - Shifts the smooth transition lower (Y = 0.105..0.175 m glass, 0.112..0.168 m wine)
 *     so the entire sloping shoulder and upper body (46%..78% H) glow warm olive-amber.
 */
const STAGE_G1_1_GLASS: GlassOpticalPreset = {
  cacheKey: 'dauvenay-glass-thickness-g1-1',
  materialName: 'MAT_DAuvenay_Glass_OliveAmber_RT_StageG1_1',
  color: '#e6e0c6',
  transmission: 0.96,
  ior: 1.52,
  baseThickness: 0.028,
  attenuationColor: '#968728',
  attenuationDistance: 0.048,
  clearcoat: 0.18,
  clearcoatRoughness: 0.02,
  baseRangeMin: 0.0,
  baseRangeMax: 0.095,
  baseBoost: 3.4,
  basePower: 1.6,
  bodyPathScale: 1.75,
  neckPathScale: 0.42,
  neckRangeMin: 0.105,
  neckRangeMax: 0.175,
  edgeBoost: 0.0,
  edgePower: 1.0,
};

const STAGE_G1_1_WINE: WineOpticalPreset = {
  cacheKey: 'dauvenay-wine-depth-g1-1',
  materialName: 'MAT_DAuvenay_WineLiquid_RT_StageG1_1',
  lowerColor: '#261f08',
  upperColor: '#b0982e',
  gradMinY: 0.112,
  gradMaxY: 0.168,
  gradPower: 1.0,
  roughness: 0.16,
  metalness: 0.0,
  ior: 1.335,
  specularIntensity: 0.65,
};

/**
 * Experimental Stage G1.2a glass-only absorption preset.
 * Widens the shoulder-to-neck optical path ramp (0.095 -> 0.245 m) with cleaner
 * olive-gold attenuation (#a89b32, distance 0.056 m) and lower neckPathScale (0.24)
 * to eliminate upper-shoulder/neck murkiness while preserving the dark base/punt.
 */
const STAGE_G1_2A_GLASS: GlassOpticalPreset = {
  cacheKey: 'dauvenay-glass-thickness-g1-2a',
  materialName: 'MAT_DAuvenay_Glass_OliveAmber_RT_StageG1_2A',
  color: '#e6e0c6',
  transmission: 0.96,
  ior: 1.52,
  baseThickness: 0.028,
  attenuationColor: '#a89b32',
  attenuationDistance: 0.056,
  clearcoat: 0.18,
  clearcoatRoughness: 0.02,
  baseRangeMin: 0.0,
  baseRangeMax: 0.095,
  baseBoost: 3.4,
  basePower: 1.6,
  bodyPathScale: 1.8,
  neckPathScale: 0.24,
  neckRangeMin: 0.095,
  neckRangeMax: 0.245,
  edgeBoost: 0.0,
  edgePower: 1.0,
};

/**
 * Experimental Stage M2.1 glass-only transmission & attenuation preset.
 * Calibrated against `approved-bottle-visual-target.png`:
 *   - Shifts attenuation warmer toward restrained golden-amber olive (`#b08e26`)
 *     with slightly higher transmission (`0.97`) and `attenuationDistance: 0.058 m`.
 *   - Adds physically motivated curved-shell grazing-edge optical path lengthening
 *     (`edgeBoost: 2.2`, `edgePower: 2.4`) computed from world-space `n` and `v`
 *     inside `transmission_fragment` — producing a luminous golden-amber core framed
 *     by naturally darker olive-brown silhouette edges while keeping the empty neck
 *     clear (`neckPathScale: 0.22`).
 */
const STAGE_M2_1_GLASS: GlassOpticalPreset = {
  cacheKey: 'dauvenay-glass-thickness-m2-1',
  materialName: 'MAT_DAuvenay_Glass_OliveAmber_RT_StageM2_1',
  color: '#efe4c2',
  transmission: 0.97,
  ior: 1.52,
  baseThickness: 0.028,
  attenuationColor: '#b08e26',
  attenuationDistance: 0.058,
  clearcoat: 0.18,
  clearcoatRoughness: 0.02,
  baseRangeMin: 0.0,
  baseRangeMax: 0.095,
  baseBoost: 3.4,
  basePower: 1.6,
  bodyPathScale: 1.75,
  neckPathScale: 0.22,
  neckRangeMin: 0.095,
  neckRangeMax: 0.245,
  edgeBoost: 2.2,
  edgePower: 2.4,
};

/**
 * Locked Stage B label calibration preset for `Bottle_Label_Temp_2013`.
 */
const STAGE_B1_LABEL: LabelCalibrationPreset = {
  materialName: 'MAT_DAuvenay_Label_2013_RT_StageB1',
  color: '#ffffff',
  roughness: 1.0,
  specularIntensity: 0.12,
  sheen: 0.08,
  sheenColor: '#f4efe2',
  sheenRoughness: 0.85,
  normalScale: 0.16,
  envMapIntensity: 0.55,
  maxAnisotropy: 8,
};

/**
 * Stage C wax capsule calibration preset for `Bottle_WaxCapsule_2013`.
 * Preserves embedded muted golden-ochre albedo, roughness, and normal maps while
 * calibrating dielectric satin wax response (IOR 1.44, restrained specular,
 * soft broad clearcoat lobe, and subtle warm edge-wrap sheen approximating Cycles SSS).
 */
const STAGE_C1_WAX: WaxCalibrationPreset = {
  materialName: 'MAT_DAuvenay_Wax_OchreSatin_RT_StageC1',
  color: '#ffffff',
  roughness: 0.94,
  metalness: 0.0,
  ior: 1.44,
  specularIntensity: 0.48,
  specularColor: '#f6e9c8',
  clearcoat: 0.1,
  clearcoatRoughness: 0.42,
  sheen: 0.18,
  sheenColor: '#d4b45c',
  sheenRoughness: 0.72,
  normalScale: 0.24,
  envMapIntensity: 0.75,
  maxAnisotropy: 8,
};

interface GlassReflectionPreset {
  readonly materialNameSuffix: string;
  readonly envMapIntensity: number;
  readonly specularIntensity: number;
  readonly specularColor: string;
  readonly clearcoat: number;
  readonly clearcoatRoughness: number;
  readonly normalScale: number;
  readonly maxAnisotropy: number;
}

/**
 * Preserved Stage A.2 baseline glass reflection parameters (rollback point).
 */
const STAGE_A2_GLASS_REFLECTION: GlassReflectionPreset = {
  materialNameSuffix: 'StageA2',
  envMapIntensity: 1.0,
  specularIntensity: 1.0,
  specularColor: '#ffffff',
  clearcoat: 0.18,
  clearcoatRoughness: 0.02,
  normalScale: 0.022,
  maxAnisotropy: 1,
};

/**
 * Stage G1 glass reflection refinement for `Bottle_Glass_2013`.
 * Preserves Stage A.2 vertical olive-amber Beer-Lambert optics 100% untouched
 * while refining Fresnel reflection balance, warm daylight specular tint,
 * natural blown-glass clearcoat roll-off, and subtle moulded-glass micro-undulation.
 */
const STAGE_G1_GLASS_REFLECTION: GlassReflectionPreset = {
  materialNameSuffix: 'StageG1',
  envMapIntensity: 1.35,
  specularIntensity: 0.82,
  specularColor: '#f7f2e4',
  clearcoat: 0.24,
  clearcoatRoughness: 0.045,
  normalScale: 0.032,
  maxAnisotropy: 8,
};

type GlassOpticalStageKey = 'A1' | 'A2' | 'G1_1' | 'G1_2A' | 'M2_1';
type WineOpticalStageKey = 'A1' | 'A2' | 'G1_1';

const GLASS_OPTICAL_PRESETS: Record<GlassOpticalStageKey, GlassOpticalPreset> = {
  A1: STAGE_A1_GLASS,
  A2: STAGE_A2_GLASS,
  G1_1: STAGE_G1_1_GLASS,
  G1_2A: STAGE_G1_2A_GLASS,
  M2_1: STAGE_M2_1_GLASS,
};

const WINE_OPTICAL_PRESETS: Record<WineOpticalStageKey, WineOpticalPreset> = {
  A1: STAGE_A1_WINE,
  A2: STAGE_A2_WINE,
  G1_1: STAGE_G1_1_WINE,
};

/**
 * Independent versioned rollback toggles:
 *   - Default gallery stays 100% unchanged at `'G1_2A'` until M2.1 is approved.
 *   - In dev mode, `?glass=m2_1` (or `?glass=g1_2a`, `?glass=a2`, `?glass=g1_1`)
 *     switches ONLY `Bottle_Glass_2013` optics for instant A/B comparison under Test B.
 */
const DEFAULT_GLASS_OPTICAL_STAGE: GlassOpticalStageKey = 'G1_2A';
const ACTIVE_WINE_OPTICAL_STAGE: WineOpticalStageKey = 'G1_1';
const ACTIVE_GLASS_REFLECTION_STAGE: 'A2' | 'G1' = 'G1';
const ACTIVE_LABEL_STAGE: 'RAW' | 'B1' = 'B1';
const ACTIVE_WAX_STAGE: 'RAW' | 'C1' = 'C1';

function resolveGlassOpticalStage(): GlassOpticalStageKey {
  if (!import.meta.env.DEV || typeof window === 'undefined') {
    return DEFAULT_GLASS_OPTICAL_STAGE;
  }
  const param = new URLSearchParams(window.location.search)
    .get('glass')
    ?.toUpperCase();
  if (
    param === 'A1' ||
    param === 'A2' ||
    param === 'G1_1' ||
    param === 'G1_2A' ||
    param === 'M2_1'
  ) {
    return param;
  }
  return DEFAULT_GLASS_OPTICAL_STAGE;
}

const ACTIVE_GLASS_REFLECTION =
  ACTIVE_GLASS_REFLECTION_STAGE === 'G1'
    ? STAGE_G1_GLASS_REFLECTION
    : STAGE_A2_GLASS_REFLECTION;
const ACTIVE_WINE = WINE_OPTICAL_PRESETS[ACTIVE_WINE_OPTICAL_STAGE];

/**
 * Non-destructive Beer-Lambert optical path modulation for Three.js transmission.
 */
function applyPhysicalGlassThicknessGradient(
  mat: THREE.MeshPhysicalMaterial,
  preset: GlassOpticalPreset,
): void {
  mat.customProgramCacheKey = () => preset.cacheKey;
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uBaseRange = {
      value: new THREE.Vector2(preset.baseRangeMin, preset.baseRangeMax),
    };
    shader.uniforms.uNeckRange = {
      value: new THREE.Vector2(preset.neckRangeMin, preset.neckRangeMax),
    };
    shader.uniforms.uPathParams = {
      value: new THREE.Vector4(
        preset.bodyPathScale,
        preset.neckPathScale,
        preset.baseBoost,
        preset.basePower,
      ),
    };
    shader.uniforms.uEdgeParams = {
      value: new THREE.Vector2(preset.edgeBoost, preset.edgePower),
    };

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
varying float vBottleY;`,
      )
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
vBottleY = position.y;`,
      );

    // Inject vertical + world-space curved-shell grazing optical path length
    // AFTER world-space `v` and `n` are computed in `transmission_fragment`
    // and BEFORE `getIBLVolumeRefraction()` consumes `material.thickness`.
    const modulatedTransmission = THREE.ShaderChunk.transmission_fragment.replace(
      'vec3 n = inverseTransformDirection( normal, viewMatrix );',
      `vec3 n = inverseTransformDirection( normal, viewMatrix );
float baseT = clamp( 1.0 - smoothstep( uBaseRange.x, uBaseRange.y, vBottleY ), 0.0, 1.0 );
float basePath = uPathParams.z * pow( baseT, uPathParams.w );
float neckT = smoothstep( uNeckRange.x, uNeckRange.y, vBottleY );
float verticalScale = mix( uPathParams.x, uPathParams.y, neckT ) + basePath;
float ndotv = clamp( abs( dot( normalize( n ), v ) ), 0.0, 1.0 );
float edgeScale = 1.0 + uEdgeParams.x * pow( 1.0 - ndotv, uEdgeParams.y );
material.thickness = thickness * verticalScale * edgeScale;`,
    );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
uniform vec2 uBaseRange;
uniform vec2 uNeckRange;
uniform vec4 uPathParams;
uniform vec2 uEdgeParams;
varying float vBottleY;`,
      )
      .replace('#include <transmission_fragment>', modulatedTransmission);
  };
}

/**
 * Non-destructive vertical chord-depth shading for the internal wine volume.
 */
function applyWineDepthGradient(
  mat: THREE.MeshPhysicalMaterial,
  preset: WineOpticalPreset,
): void {
  const lower = new THREE.Color(preset.lowerColor);
  const upper = new THREE.Color(preset.upperColor);

  mat.customProgramCacheKey = () => preset.cacheKey;
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uWineLowerColor = { value: lower };
    shader.uniforms.uWineUpperColor = { value: upper };
    shader.uniforms.uWineGradParams = {
      value: new THREE.Vector3(preset.gradMinY, preset.gradMaxY, preset.gradPower),
    };

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
varying float vWineY;`,
      )
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
vWineY = position.y;`,
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
uniform vec3 uWineLowerColor;
uniform vec3 uWineUpperColor;
uniform vec3 uWineGradParams;
varying float vWineY;`,
      )
      .replace(
        'vec4 diffuseColor = vec4( diffuse, opacity );',
        `float wineGrad = pow( smoothstep( uWineGradParams.x, uWineGradParams.y, vWineY ), uWineGradParams.z );
vec3 wineCol = mix( uWineLowerColor, uWineUpperColor, wineGrad );
vec4 diffuseColor = vec4( wineCol, opacity );`,
      );
  };
}

/**
 * Locked Domaine d'Auvenay Chevalier-Montrachet 2013 bottle asset (V1.2).
 * Preserves the immutable GLB geometry, UVs, textures, and world transform
 * (aligned to the 1.08 m pedestal top at [0, 1.08, -1.15], +40 deg Y-yaw).
 *
 * Active stages:
 *   - Stage A.2 (locked): `Bottle_Glass_2013` & `Bottle_WineLiquid_2013`
 *   - Stage B (locked)  : `Bottle_Label_Temp_2013`
 *   - Stage C (active)  : `Bottle_WaxCapsule_2013`
 * Shared useGLTF-cached geometries and textures are never disposed on unmount.
 */
export function GrandCruBottle() {
  const { scene } = useGLTF(BOTTLE_MODEL_PATH);
  const gl = useThree((state) => state.gl);

  useEffect(() => {
    const activeGlass = GLASS_OPTICAL_PRESETS[resolveGlassOpticalStage()];
    const originalMaterials = new Map<
      THREE.Mesh,
      THREE.Material | THREE.Material[]
    >();
    const originalAnisotropy = new Map<THREE.Texture, number>();
    const clonedMaterials: THREE.Material[] = [];

    const maxGpuAniso = gl.capabilities.getMaxAnisotropy();

    const configureAnisotropy = (
      textures: Array<THREE.Texture | null>,
      cap: number,
      srgbMap?: THREE.Texture | null,
    ) => {
      const target = Math.min(cap, maxGpuAniso);
      for (const tex of textures) {
        if (!tex) continue;
        if (!originalAnisotropy.has(tex)) {
          originalAnisotropy.set(tex, tex.anisotropy);
        }
        tex.anisotropy = target;
        tex.minFilter = THREE.LinearMipmapLinearFilter;
        tex.magFilter = THREE.LinearFilter;
        tex.generateMipmaps = true;
        if (srgbMap && tex === srgbMap) {
          tex.colorSpace = THREE.SRGBColorSpace;
        }
        tex.needsUpdate = true;
      }
    };

    scene.traverse((child) => {
      if (!(child instanceof THREE.Mesh)) {
        return;
      }

      if (child.name === 'Bottle_WineLiquid_2013') {
        child.castShadow = false;
        child.receiveShadow = false;
      } else {
        child.castShadow = true;
        child.receiveShadow = true;
      }

      if (
        child.name === 'Bottle_Glass_2013' &&
        child.material instanceof THREE.MeshPhysicalMaterial
      ) {
        originalMaterials.set(child, child.material);
        const glassMat = child.material.clone();
        glassMat.name = `${activeGlass.materialName}_${ACTIVE_GLASS_REFLECTION.materialNameSuffix}`;
        glassMat.color.set(activeGlass.color);
        glassMat.transmission = activeGlass.transmission;
        glassMat.ior = activeGlass.ior;
        glassMat.thickness = activeGlass.baseThickness;
        glassMat.attenuationColor.set(activeGlass.attenuationColor);
        glassMat.attenuationDistance = activeGlass.attenuationDistance;
        glassMat.envMapIntensity = ACTIVE_GLASS_REFLECTION.envMapIntensity;
        glassMat.specularIntensity = ACTIVE_GLASS_REFLECTION.specularIntensity;
        glassMat.specularColor.set(ACTIVE_GLASS_REFLECTION.specularColor);
        glassMat.clearcoat = ACTIVE_GLASS_REFLECTION.clearcoat;
        glassMat.clearcoatRoughness = ACTIVE_GLASS_REFLECTION.clearcoatRoughness;
        glassMat.normalScale.set(
          ACTIVE_GLASS_REFLECTION.normalScale,
          ACTIVE_GLASS_REFLECTION.normalScale,
        );
        glassMat.side = THREE.FrontSide;

        if (ACTIVE_GLASS_REFLECTION.maxAnisotropy > 1) {
          configureAnisotropy(
            [glassMat.roughnessMap, glassMat.normalMap],
            ACTIVE_GLASS_REFLECTION.maxAnisotropy,
          );
        }

        applyPhysicalGlassThicknessGradient(glassMat, activeGlass);
        glassMat.needsUpdate = true;

        child.material = glassMat;
        clonedMaterials.push(glassMat);
      } else if (
        child.name === 'Bottle_WineLiquid_2013' &&
        child.material instanceof THREE.Material
      ) {
        originalMaterials.set(child, child.material);
        const wineMat = new THREE.MeshPhysicalMaterial({
          name: ACTIVE_WINE.materialName,
          color: new THREE.Color(ACTIVE_WINE.upperColor),
          roughness: ACTIVE_WINE.roughness,
          metalness: ACTIVE_WINE.metalness,
          ior: ACTIVE_WINE.ior,
          specularIntensity: ACTIVE_WINE.specularIntensity,
          transmission: 0,
          transparent: false,
          side: THREE.FrontSide,
        });
        applyWineDepthGradient(wineMat, ACTIVE_WINE);
        wineMat.needsUpdate = true;

        child.material = wineMat;
        clonedMaterials.push(wineMat);
      } else if (
        ACTIVE_LABEL_STAGE === 'B1' &&
        child.name === 'Bottle_Label_Temp_2013' &&
        child.material instanceof THREE.MeshPhysicalMaterial
      ) {
        originalMaterials.set(child, child.material);
        const labelMat = child.material.clone();
        labelMat.name = STAGE_B1_LABEL.materialName;
        labelMat.color.set(STAGE_B1_LABEL.color);
        labelMat.roughness = STAGE_B1_LABEL.roughness;
        labelMat.specularIntensity = STAGE_B1_LABEL.specularIntensity;
        labelMat.sheen = STAGE_B1_LABEL.sheen;
        labelMat.sheenColor.set(STAGE_B1_LABEL.sheenColor);
        labelMat.sheenRoughness = STAGE_B1_LABEL.sheenRoughness;
        labelMat.normalScale.set(
          STAGE_B1_LABEL.normalScale,
          STAGE_B1_LABEL.normalScale,
        );
        labelMat.envMapIntensity = STAGE_B1_LABEL.envMapIntensity;
        labelMat.side = THREE.FrontSide;

        configureAnisotropy(
          [labelMat.map, labelMat.roughnessMap, labelMat.normalMap],
          STAGE_B1_LABEL.maxAnisotropy,
          labelMat.map,
        );

        labelMat.needsUpdate = true;
        child.material = labelMat;
        clonedMaterials.push(labelMat);
      } else if (
        ACTIVE_WAX_STAGE === 'C1' &&
        child.name === 'Bottle_WaxCapsule_2013' &&
        child.material instanceof THREE.MeshPhysicalMaterial
      ) {
        originalMaterials.set(child, child.material);
        const waxMat = child.material.clone();
        waxMat.name = STAGE_C1_WAX.materialName;
        waxMat.color.set(STAGE_C1_WAX.color);
        waxMat.roughness = STAGE_C1_WAX.roughness;
        waxMat.metalness = STAGE_C1_WAX.metalness;
        waxMat.ior = STAGE_C1_WAX.ior;
        waxMat.specularIntensity = STAGE_C1_WAX.specularIntensity;
        waxMat.specularColor.set(STAGE_C1_WAX.specularColor);
        waxMat.clearcoat = STAGE_C1_WAX.clearcoat;
        waxMat.clearcoatRoughness = STAGE_C1_WAX.clearcoatRoughness;
        waxMat.sheen = STAGE_C1_WAX.sheen;
        waxMat.sheenColor.set(STAGE_C1_WAX.sheenColor);
        waxMat.sheenRoughness = STAGE_C1_WAX.sheenRoughness;
        waxMat.normalScale.set(
          STAGE_C1_WAX.normalScale,
          STAGE_C1_WAX.normalScale,
        );
        waxMat.envMapIntensity = STAGE_C1_WAX.envMapIntensity;
        waxMat.side = THREE.FrontSide;

        configureAnisotropy(
          [waxMat.map, waxMat.roughnessMap, waxMat.normalMap],
          STAGE_C1_WAX.maxAnisotropy,
          waxMat.map,
        );

        waxMat.needsUpdate = true;
        child.material = waxMat;
        clonedMaterials.push(waxMat);
      }
    });

    return () => {
      // Restore original cached GLB materials & texture anisotropy; dispose only cloned materials.
      originalMaterials.forEach((origMat, mesh) => {
        mesh.material = origMat;
      });
      originalAnisotropy.forEach((aniso, tex) => {
        tex.anisotropy = aniso;
        tex.needsUpdate = true;
      });
      clonedMaterials.forEach((mat) => mat.dispose());
    };
  }, [scene, gl]);

  return <primitive object={scene} />;
}

useGLTF.preload(BOTTLE_MODEL_PATH);
