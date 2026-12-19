# A small rick above West Row

The [upper store](../../../tools/blender/holding_rick.py) tests holding a batch of unthreshed cereal for later work. [Neighbouring activities](../../../tools/blender/holding_neighbours.py) add it only on the extended green terrain. Remove that call to leave the yard open, with no change to grading or the two households.

## Evidence and interpretation

**E** [Dyer in W1, pp. 315–316](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/A_History_of_Wharram_Percy_and_its_Neighbours.pdf#page=331) describes a circular stone surface about 1.5 m across in the yard of Site 9, Area 10. It could have supported a small stack or served as a threshing floor. That find comes from another part of the village. A yard could also hold hay or legumes.

**E** The [W6 survey, pp. 61–62](https://historicengland.org.uk/research/results/reports/6454/WharramPercyDesertedMedievalVillageNorthYorkshire_ArchaeologicalInvestigationandSurvey_SurveyReport#page=67) suggests a court near the north-east corner of Toft 20. The earthworks and [W7 survey plan](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-1031-1/dissemination/pdf/Wharram_fold-out2x1a.pdf) do not locate a rick or establish the layout of this court in 1368.

**R** [Gardiner, pp. 24–25 and 35](https://eureact.unisi.it/wp-content/uploads/sites/39/2016/12/A._Vigil_Escalera_G._Bianchi_J._A._Quiro.compressed-ilovepdf-compressed-ilovepdf-compressed.pdf#page=24) discusses inward-facing heads, a weathering layer and the advantage of smaller batches. A separate Wharram example around 1200 had a central post and enclosing ditch. This trial combines a post with the diameter of the stone surface. It omits the ditch. The age of the wider upper profile is uncertain.

**C** Local east 8.26 m, north 61.02 m is a placement trial. Two irregular chalk courses and darker packing carry 93 bound sheaves in six staggered tiers. The crop, shallow outward spread, exposed heels, crown, ties, pole and timing before threshing are choices. The scene assigns no particular crop species, household or rights. The existing chalk, earth, bark, laid and cut straw and cord materials keep the bindings and ends distinct at close range.

The weathered cut faces break into overlapping clusters. Each sheaf has seven small clumps of short ends, each with a hollow stalk and a longer peeling sheath. The narrow returns inside the hollow stalks and the changing depth of the cuts catch light between their neighbours. These forms and their counts describe the artwork. No individual harvest or bundle size can be recovered from the platform.

## Checks and review views

Run the [BlenderCLI check](../../../tools/blender/holding_rick_check.py) from the repository root. For a scene comparison, append a village JSON path with its matching binary alongside.

```powershell
& 'D:\BlenderCLR\install\blender.exe' tools/blender/holding_rick_check.py
```

The seven groups have 311,775 source vertices, 320,189 after chart splits and 578,138 triangles. Twelve narrow collision boxes approximate the rounded edge. The isolated terrain retained its original four neighbour barriers. The extended trial added only the twelve store boxes.

All 6,946 closed pieces connect to ground. Each attached stalk, clump and tie also connects to its own sheaf. The crop extends to a radius of 0.993 m within the 1.02 m barrier. Each of the 14 lowest sheaves intersects its bedding or stone support. At 97 azimuths, rays 42 mm below and 24 mm above the stand top meet the assembly. These are geometry checks. Load capacity and water shedding remain open.

The centre lies 6.725 m from Road 1B and 7.306 m from Track 4. A sampled approach from the track, a complete walking circuit and five sightlines cleared the prior village 24 obstacles. The stand top is at local z −0.377 m. Review positions are local world metres and horizontal fields of view.

| View | Eye | Aim | FOV |
| --- | --- | --- | ---: |
| Track approach | 13.85, 56.15, 1.201 | 8.26, 61.02, 0.600 | 65° |
| Cut ends and twists | 10.62, 61.86, 1.096 | 8.26, 61.02, 0.709 | 78° |
| Broken clusters | 9.841, 60.861, 0.223 | 9.045, 60.957, 0.107 | 65° |
| Stone and bedding | 9.839, 60.451, −0.346 | 8.874, 60.762, −0.438 | 78° |
| Uphill bearing | 6.795, 60.372, −0.198 | 7.649, 60.72, −0.354 | 74° |
