# Gray's Skeleton — asset brief

ASSET      SK_GraysSkeleton — adult human skeleton in the anatomical position; study model built one bone per object.
CATEGORY   prop / study model (biped skeleton, rigid separate parts).
VIEWS      Gray 190 skull anterior (frontal engraving, subject fills the frame; plate mask aspect 0.64)
           Gray 188 skull lateral (left lateral, fills the frame; mask aspect 1.07)
           Gray 194 skull sagittal section (medial surface reference only)
           Gray 84 cervical vertebra (oblique, shape only)
           Gray 111 vertebral column lateral (left lateral, column fills height; mask aspect 0.18)
           Gray 93 lumbar vertebra (oblique, shape only)
           Gray 95 sacrum, pelvic surface (shape and foramina)
           Gray 96 sacrum, dorsal surface (dorsal; mask aspect 0.98 because the plate includes cut ilia)
           Gray 112 thorax anterior (frontal, sternum + ribs + costal cartilages; mask aspect 0.74)
           Gray 113 thorax posterior (posterior; mask aspect 0.67)
           Gray 114 thorax lateral (right lateral; mask aspect 0.59)
           Gray 115 sternum + costal cartilages (frontal, strip plate)
           Gray 202 / 203 scapula, anterior / posterior (posterior mask aspect 0.68)
           Gray 204 thorax and shoulder girdle posterior (overview)
           Gray 207 humerus anterior (left; mask aspect 0.24)
           Gray 213 radius + ulna anterior (left; mask aspect 0.30)
           Gray 220 hand volar (right, fingers extended and fanned; mask aspect 0.65)
           Gray 235 hip bone external surface (right, fills frame)
           Gray 241 articulated pelvis (anterior; width/height 1.25)
           Gray 244 femur anterior (right; mask aspect 0.23)
           Gray 258 tibia + fibula anterior (right; mask aspect 0.24; red ligament annotations excluded)
           Gray 268 foot dorsal (right, toes down, big toe to the right; mask aspect 0.37)
           All plates are public-domain engravings from Gray's Anatomy (1918), collated in reference/plates/.
SCALE      1 unit = 1 m. Adult height 1.70 m vertex to ground (anthropometric anchor; no full-skeleton plate exists).
           Skull vertex 1.700, chin 1.486 (skull height 0.214 m, width across the cranium/zygomatic arches 0.137 m).
           C1 1.532, sacral promontory 0.958, coccyx tip 0.826 (C1-to-coccyx span 0.706 m).
           Shoulder joint 1.403, elbow 1.095, wrist 0.835, fingertip ~0.635.
           Hip joint 0.900, knee joint 0.470, ankle 0.075, sole z = 0. Feet turn out 7 degrees.
PROPORTIONS Ratios measured from the cleaned plate silhouettes (labels and leader lines excluded) and used as build targets:
           skull anterior width/height            0.64   (Gray 190)           model 0.64-0.65
           skull lateral length/height            1.07   (Gray 188)           model 1.00-1.02
           thorax anterior width/height           0.74   (Gray 112)           model ~0.78
           thorax posterior width/height          0.67   (Gray 113)           model ~0.78
           thorax lateral depth/height            0.59   (Gray 114)           model ~0.62
           pelvis width/height                    1.25   (Gray 241)           model 1.22
           vertebral column lateral width/height  0.18   (Gray 111)           model 0.21
           scapula width/height                   0.68   (Gray 203)           model 0.59
           humerus width/height                   0.24   (Gray 207)           model 0.21
           radius + ulna width/height             0.30   (Gray 213)           model 0.25
           hand width/height                      0.65   (Gray 220)           model 0.67
           femur width/height                     0.23   (Gray 244)           model 0.23
           tibia + fibula width/height            0.24   (Gray 258)           model 0.21
           foot width/height                      0.37   (Gray 268)           model 0.39
           Overall segment lengths against the 1.70 m stature: femur 0.253, tibia 0.236, humerus 0.190,
           radius 0.146, hand 0.119, foot 0.159, skull height 0.126, spine 0.415.
PARTS      Skull (61 objects): Frontal, Parietal.R/L, Occipital, Temporal.R/L, Sphenoid (vault shell patches with
           suture-thickness walls and temporal fossa), Maxilla.R/L, Zygomatic.R/L, Nasal.R/L, Lacrimal.R/L,
           InferiorConcha.R/L, Vomer, Palatine.R/L, Ethmoid, Mandible, Hyoid, Malleus/Incus/Stapes.R/L, and 32
           individual teeth. Maxilla, zygomatic and frontal bones carry smooth orbital rim arcs around recessed
           orbital cavities; the piriform nasal aperture is open between the maxillae below the nasal bones.
           VertebralColumn (49): C1-C7, T1-T12, L1-L5, Sacrum, Coccyx, 23 intervertebral discs (Disc_C2_C3 ... Disc_L5_S1).
           Thorax (45): Sternum, 12 pairs of ribs (Rib.01.R ... Rib.12.L), 10 pairs of costal cartilages.
           UpperLimb.R/L (32 each): Clavicle, Scapula, Humerus, Radius, Ulna, 8 carpals, 5 metacarpals, 14 phalanges.
           Pelvis (2): OsCoxae.R/L (ilium, ischium, pubis and acetabulum as one hip bone each).
           LowerLimb.R/L (30 each): Femur, Patella, Tibia, Fibula, 7 tarsals, 5 metatarsals, 14 toe phalanges.
           Totals: 206 bone objects + 32 teeth + 23 discs + 20 costal cartilages = 281 separate objects.
SILHOUETTE The five features that must read at full-body scale: cranial vault above a distinct facial skeleton and jaw; S-curved spine with thoracic kyphosis and lumbar lordosis; barrel ribcage narrowing to the costal arch; flared iliac wings over the pelvic inlet and hip joints; straight long bones with flared epiphyses, plus hands and feet with individually separated digits.
MATERIALS  Bone: warm ivory (0.700, 0.605, 0.455), roughness 0.46, specular 0.32. Cartilage: cool blue-grey (0.520, 0.620, 0.660), roughness 0.30. Enamel: off-white (0.860, 0.840, 0.770), roughness 0.22. IntervertebralDisc: grey-tan (0.500, 0.470, 0.420), roughness 0.58. No painted decoration; shading comes from geometry and surface roughness.
ARTICULATION Rigid anatomical study pose, no armature. Every bone remains a separate named object so a later rig or interactive viewer can address it. No animation required for the skeleton milestone.
INFERRED   - The plate set is regional, not a full articulated skeleton sheet: joint levels, standing posture, overall 1.70 m scale, arm hang and foot spacing come from standard adult anthropometry and are inferred.
           - Surfaces shown only in one view (e.g. scapula costal surface, femoral linea aspera, palate, occipital base) are inferred from generic anatomy and mirrored where appropriate.
           - Skull lateral length/height is built at ~1.0 instead of the plate's 1.07: the engraving exaggerates prognathism relative to craniometric means; the plate value is recorded as a deliberate deviation.
           - Nasal and lacrimal bones, orbital walls and palate are simplified; facial bones are smooth sculpted
             volumes with recessed orbital cavities, not voxel-thick cancellous bone.
           - Sacral foramina are not cut as holes; ribs 11-12 are simplified floating tips; costal cartilages 8-10 join the costal margin by overlap rather than a fused synchondrosis.
           - Auditory ossicles are modelled as small named bones inside the middle ear region, not visible externally.
           - Left/right symmetry is enforced: paired bones are generated from one measurement set, so no normal asymmetry exists.
TARGET     Blender 4.2 LTS master + GLB delivery export; orthographic review renders (Cycles CPU, AgX) at 1000 px full-body height and 15 close-ups; silhouette gate metrics against cleaned plate masks in docs/review/metrics.json and docs/review/blockout/metrics.json. Primary use is study and labelled viewing; no game-engine target.
