# Gray's Skeleton — asset brief (1 mm voxel rebuild)

ASSET      SK_GraysSkeleton — adult skeleton rebuilt brick-by-brick as 1 mm voxel blocks, 1.30 m tall.
CATEGORY   prop / study model (biped skeleton, plate-derived voxel occupancy).
VIEWS      Same Gray's Anatomy (1918) plate set in reference/plates/: skull anterior (Gray190) + lateral (Gray188);
           thorax anterior (Gray112) + posterior (Gray113) + lateral (Gray114); vertebral column lateral (Gray111);
           pelvis (Gray241); scapulae (Gray202/203); humerus (Gray207); forearm (Gray213); hand (Gray220);
           hip bone (Gray235); femur (Gray244); leg (Gray258); foot (Gray268); plus sternum, sacrum, vertebrae plates.
SCALE      1 unit = 1 m. Target height 1.30 m (vertex to ground); 1300 voxels tall at 1 mm per block.
           Landmarks from the 1.70 m table are scaled by 1.30/1.70 = 0.7647 before voxel placement.
           Origin on the ground between the feet, Z up, +Y anterior, +X subject's right.
PROPORTIONS The voxel grids use the cleaned plate silhouettes directly, so each evaluated view reproduces the plate's
           aspect ratio: skull front 0.64, skull side 1.07, thorax front 0.74, thorax side 0.59, pelvis 1.25,
           humerus 0.24, forearm 0.30, hand 0.65, femur 0.23, leg 0.24, foot 0.37, scapula 0.68.
PARTS      58 separate voxel objects in 8 collections:
           Skull (1): Skull — front+side visual hull with carved engraving relief.
           VertebralColumn (24): C1-C7, T1-T12, L1-L5 split from the lateral column plate.
           Thorax (1): Thorax — front plate extruded with barrel depth, intercostal gaps open.
           Pelvis (4): Sacrum, Coccyx, OsCoxae.R, OsCoxae.L (obturator foramina kept as holes).
           UpperLimb.R/L (8 each): Clavicle, Scapula, Humerus, Radius, Ulna, Carpals, Metacarpals, Phalanges.
           LowerLimb.R/L (6 each): Femur, Tibia, Fibula, Tarsals, Metatarsals, Phalanges.
           Each part is a flat-shaded greedy mesh of exact 1 mm cubes; every vertex is on the 1 mm grid and every
           face is axis-aligned.
SILHOUETTE Each rendered view matches the cleaned plate silhouette at 1 mm resolution: skull, limbs, hand, foot,
           scapula, pelvis and thorax lateral exceed 0.90 silhouette IoU; thorax front/posterior and spine are lower
           because the voxel hull is a single solid projection rather than a fully separated rib-by-rib rebuild.
MATERIALS  Bone: warm tan Principled material (linear 0.38, 0.29, 0.17), roughness 0.58, flat-shaded block faces.
ARTICULATION Rigid anatomical study pose, no armature; parts remain separate named objects.
INFERRED   - No full articulated skeleton plate exists: joint placement, stance and the 1.30 m height are inferred
             from adult anthropometry scaled from the 1.70 m table.
           - Depth for single-view bones is inferred by distance-transform inflation of the plate silhouette;
             skull depth comes from the intersection of the front and side silhouettes.
           - Ribs are a front-plate extrusion with a barrel depth profile, not individually separated costal arcs;
             sacrum/coccyx come from the pelvis plate; discs, separate teeth and auditory ossicles are not separate
             objects in this voxel pass.
           - Engraving relief carving is applied to the skull front; other single-view parts are solid silhouettes.
           - Left/right symmetry is enforced for paired bones; pelvis halves are mirrored.
TARGET     Blender 4.2 LTS + GLB export; 19 orthographic review renders scaled to 1.30 m; compare sheets and
           silhouette IoU in docs/review/metrics.json. Primary use is study and labelled viewing.
