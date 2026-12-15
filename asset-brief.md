# Gray's Skeleton — asset brief

ASSET      SK_GraysSkeleton — adult human skeleton in the anatomical position; study model built one bone per object.
CATEGORY   prop / study model (biped skeleton, rigid separate parts).
VIEWS      Gray 190 skull anterior (frontal, orthographic-ish engraving, subject fills ~83% height, ground n/a)
           Gray 188 skull lateral (left lateral, subject fills ~99% height)
           Gray 194 skull sagittal section (medial surface reference only)
           Gray 84 cervical vertebra (oblique, shape only)
           Gray 111 vertebral column lateral (left lateral, column plus labels fills ~85% width, ~99% height)
           Gray 93 lumbar vertebra (oblique, shape only)
           Gray 95 sacrum, pelvic surface (crop; shape and foramina)
           Gray 96 sacrum, dorsal surface (dorsal, fills frame)
           Gray 112 thorax anterior (frontal, sternum + ribs + costal cartilages, fills ~76% width, ~96% height)
           Gray 113 thorax posterior (posterior, fills frame)
           Gray 114 thorax lateral (right lateral, fills frame)
           Gray 115 sternum + costal cartilages (frontal, strip plate)
           Gray 202 / 203 scapula, anterior / posterior (fills frame)
           Gray 204 thorax and shoulder girdle posterior (overview)
           Gray 207 humerus anterior (left, long bone fills ~96% height)
           Gray 213 radius + ulna anterior (left, fills ~97% height)
           Gray 220 hand volar (right, fingers extended, fills frame)
           Gray 235 hip bone external surface (right, fills frame)
           Gray 241 articulated pelvis (anterior, fills frame, width > height)
           Gray 244 femur anterior (right, fills ~98% height)
           Gray 258 tibia + fibula anterior (right, fills ~96% height)
           Gray 268 foot dorsal (right, fills ~96% height)
           All plates are public-domain engravings from Gray's Anatomy (1918), collated in reference/plates/.
SCALE      1 unit = 1 m. Adult height 1.70 m vertex to ground (anthropometric anchor; no full-skeleton plate was available).
           Skull vertex 1.700, chin 1.482 (skull height 0.218 m). C1 1.532, sacral promontory 0.958, coccyx tip 0.826.
           Shoulder joint 1.403, elbow 1.095, wrist 0.835, fingertip ~0.641.
           Hip joint 0.900, knee joint 0.470, ankle 0.075, sole z = 0. Feet turn out 7 degrees.
PROPORTIONS Ratios measured from the plate crops (silhouette bounding boxes, labels excluded) and used as build targets:
           skull anterior width/height            0.64   (Gray 190)
           skull lateral length/height           1.03   (Gray 188; drafted slightly longer than anatomical 0.90, model 0.90-0.95)
           thorax anterior width/height          0.77   (Gray 112)
           thorax lateral depth/height           ~0.60 (Gray 114)
           pelvis width/height                   1.23   (Gray 241)
           spine C1-coccyx length/height         0.71/0.85 of torso? column length 0.72 m against 1.70 m = 0.42 (Gray 111)
           femur length / total height           0.433 / 1.70 = 0.255 (Gray 244)
           tibia length / total height           0.395 / 1.70 = 0.232 (Gray 258)
           humerus length / total height         0.31 / 1.71 = 0.182 (Gray 207)
           radius length / total height          0.252 / 1.70 = 0.148 (Gray 213)
           hand length / total height            0.194 / 1.70 = 0.114 (Gray 220)
           foot length / total height            0.275 / 1.70 = 0.162 (Gray 268)
           ribcage width across ribs 1-12        0.264 m, height 0.341 m (Gray 112/113)
PARTS      Skull: Frontal, Parietal.R/L, Occipital, Temporal.R/L, Sphenoid (vault patches with sutures and thickness), Maxilla.R/L, Zygomatic.R/L, Nasal.R/L, Lacrimal.R/L, InferiorConcha.R/L, Vomer, Palatine.R/L, Ethmoid, Mandible, Hyoid, 32 individual teeth.
           VertebralColumn: C1-C7, T1-T12, L1-L5, Sacrum, Coccyx, 23 intervertebral discs (Disc_C2_C3 ... Disc_L5_S1).
           Thorax: Sternum, 12 pairs of ribs (Rib.01.R ... Rib.12.L), 10 pairs of costal cartilages.
           UpperLimb.R/L: Clavicle, Scapula, Humerus, Radius, Ulna, 8 carpals, 5 metacarpals, 14 phalanges (27 hand bones).
           Pelvis: OsCoxae.R/L (ilium, ischium, pubis, acetabulum fused as one hip bone each).
           LowerLimb.R/L: Femur, Patella, Tibia, Fibula, 7 tarsals, 5 metatarsals, 14 toe phalanges (26 foot bones).
           Every part is a separate object; bones carry the Bone material, cartilages Cartilage, teeth Enamel, discs IntervertebralDisc.
SILHOUETTE The five features that must read at full-body scale: cranial vault above a distinct facial skeleton and jaw; S-curved spine with thoracic kyphosis and lumbar lordosis; barrel ribcage narrowing to the costal arch; flared iliac wings over the pelvic inlet and hip joints; straight long bones with flared epiphyses, plus hands and feet with individually separated digits.
MATERIALS  Bone: warm ivory (0.855, 0.805, 0.705), roughness 0.46, specular 0.32. Cartilage: cool blue-grey (0.690, 0.745, 0.775), roughness 0.30. Enamel: off-white (0.930, 0.915, 0.860), roughness 0.22. IntervertebralDisc: grey-tan (0.660, 0.640, 0.590), roughness 0.58. No painted decoration; shading comes from geometry and surface roughness.
ARTICULATION Rigid anatomical study pose, no armature. Every bone remains a separate named object so a later rig or interactive viewer can address it. No animation required for the skeleton milestone.
INFERRED   - The plate set is regional, not a full articulated skeleton sheet: joint levels, standing posture, overall 1.70 m scale, arm hang and foot spacing come from standard adult anthropometry and are inferred.
           - Back surfaces drawn only in anterior plates (e.g. scapula costal surface, femoral shaft linea aspera, palate) are inferred by mirroring the opposite side or by generic anatomy.
           - Skull lateral depth is reduced from the plate's 1.03 length/height ratio to 0.90-0.95, because the engraving exaggerates prognathism relative to standard craniometry.
           - Ribs 11-12 tips, costal cartilage 8-10 junctions and sacral foramina are simplified; foramina are not cut as holes in this pass.
           - Auditory ossicles (6) are not modelled; teeth are counted outside the 206-bone convention and included as 32 separate objects.
           - Left/right symmetry is enforced: paired bones are generated from one measurement set.
TARGET     Blender 4.2 LTS master + GLB delivery export; orthographic review renders (Cycles CPU, AgX) at 1000 px full-body height and close-ups; silhouette gate metrics computed against cropped plate masks in docs/review/metrics.json. No game engine target: primary use is study and labelled viewing.
