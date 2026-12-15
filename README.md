# Gray's Skeleton — 1 mm voxel rebuild

An adult skeleton rebuilt **brick by brick as 1 mm voxel blocks at 1.30 m tall**,
using the cleaned plates of Gray's Anatomy (1918, public domain) as the shape
source. Every part is real occupancy geometry: the build script fills a 1 mm
occupancy grid in numpy, then greedy-meshes it into flat-shaded, axis-aligned
1 mm block faces for Blender and GLB export.

There are no smoothed primitives in this model. Every vertex sits on the 1 mm
grid and every face is an axis-aligned block face, checked by the validator.

## How the voxels are derived from the plates

* **Skull** — front (Gray 190) and left lateral (Gray 188) plate silhouettes are
  intersected as a visual hull; the front face is then carved from the plate
  engraving so orbits, nasal aperture, teeth and jaw read in relief.
* **Thorax** — the front plate (Gray 112, intercostal spaces kept open) is
  extruded at 1 mm resolution with a barrel-shaped depth profile, flat in front
  and rounded toward the back.
* **Vertebral column** — the lateral column plate (Gray 111) is inflated across
  its width with a distance transform, then split into C1–C7, T1–T12 and L1–L5
  by the measured vertebral levels.
* **Pelvis** — front plate (Gray 241) with the two obturator foramina kept as
  real holes, inflated in depth and mirrored for exact left/right symmetry;
  split into Sacrum, Coccyx, OsCoxae.R and OsCoxae.L.
* **Limbs, shoulder blades, clavicles** — single-view plates (Gray 203, 207,
  213, 220, 244, 258, 268) are inflated from their silhouette with a distance
  transform into rounded 1 mm voxel volumes. Paired bones are split into their
  components and mirrored to the other side.

## Layout

    build/voxel_prepare.py         plates -> 1 mm occupancy grids -> greedy
                                   block meshes (numpy + Pillow + scipy)
    build/voxel_scene.py           Blender scene assembly, flat shading, GLB
    build/validate.py              1 mm grid, axis-aligned faces, height,
                                   grounding, mirror symmetry
    build/render_views.py          Cycles review renders (scaled to 1.30 m)
    build/compose_review.py        REF | RENDER | OVERLAY sheets + IoU metrics
    build/scale.py                 landmark table (used scaled by 1.30/1.70)
    reference/plates/              Gray's Anatomy plates used for the voxels
    docs/                          committed build outputs
      GraysSkeleton.blend/.glb     1 mm voxel master and delivery export
      parts.json                   per-part voxel / vertex / face / bbox index
      validation.json              validator report (1 mm grid + axis faces)
      voxel_prepare_log.txt        per-part voxel counts and mesh sizes
      render/                      full-body and close-up review renders
      review/                      compare sheets vs each plate + metrics.json

## Build numbers (latest run)

* **58 parts**, **~8.3 million occupied 1 mm voxels**
* **1.300 m tall**, 0.410 m wide, 0.240 m deep; origin on the ground between feet
* **~285k mesh vertices / ~216k quads** after greedy face merging
* **Validation PASS** — 0 vertices off the 1 mm grid, 0 non-axis-aligned faces,
  14 mirrored pairs checked, 0 mismatches
* Units: 1 Blender unit = 1 m; each building block = 0.001 m = 1 mm;
  Z up, +Y anterior, +X the subject's right

## Reference plates

All plates are from Gray's *Anatomy of the Human Body*, 20th edition (1918),
public domain, downloaded from Wikimedia Commons:

`Gray190` skull anterior, `Gray188` skull lateral, `Gray194` skull sagittal,
`Gray84` cervical vertebra, `Gray111` vertebral column lateral, `Gray93` lumbar
vertebra, `Gray95` sacrum pelvic, `Gray96` sacrum dorsal, `Gray112` thorax
anterior, `Gray113` thorax posterior, `Gray114` thorax lateral, `Gray115`
sternum/cartilages, `Gray202/203` scapula anterior/posterior, `Gray204` thorax
and shoulder girdle posterior, `Gray207` humerus, `Gray213` forearm, `Gray220`
hand, `Gray235` hip bone, `Gray241` pelvis, `Gray244` femur, `Gray258` leg,
`Gray268` foot.

## Building

The GitHub Actions workflow runs the whole pipeline headless on every push to
`build/` and commits the outputs into `docs/`. Locally, with Blender 4.2 and
Python 3 with numpy/scipy/Pillow:

    python3 build/voxel_prepare.py --out out/voxel
    blender --background --factory-startup --python build/voxel_scene.py -- \
      --voxel out/voxel --out out/GraysSkeleton.blend
    blender --background out/GraysSkeleton.blend --python build/validate.py -- \
      --out out/validation.json --manifest out/voxel/manifest.json
    blender --background out/GraysSkeleton.blend --python build/render_views.py -- \
      --out out/review/raw --mode final --samples 24
    python3 build/compose_review.py --raw out/review/raw --plates reference/plates --out out/review

## Scope

This milestone is the skeleton only. Muscles, organs, vessels/nerves and the
interactive viewer remain pending. Parts are consolidated into 58 named
regions/groups (not 206 separate bones) in this voxel pass; splitting them
further is a later refinement.

## Licence

Build code MIT. Reference plates public domain.
