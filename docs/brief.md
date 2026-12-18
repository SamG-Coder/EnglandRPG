# Project Brief — Historically Grounded Medieval England RPG

## 1. Project Vision

I want you to develop a historically grounded, highly immersive, photorealistic open-world RPG set in medieval England, taking inspiration from Kingdom Come: Deliverance 1.

The objective is not to recreate Kingdom Come: Deliverance, but to achieve a comparable or greater level of environmental authenticity, immersion, historical detail and world-building within an original English setting.

The game must use a custom game engine written in Rust, using Vulkan, with a real-time path-traced renderer designed and implemented specifically for this project.

Use Blender CLI for detailed 3D asset production and my TreeGen Studio project where appropriate for vegetation.

This is a serious, long-term game development project. It is not a benchmark, technology demonstration or one-shot generation exercise.

## 2. Development Philosophy

I do not want you to rush development, swarm tasks with agents or prioritise the number of completed features over their quality.

You must:

- Take your time researching, planning, implementing and reviewing everything.
- Work through clearly defined production milestones.
- Understand what you are implementing before writing the implementation.
- Establish quality standards before producing content at scale.
- Use subagents selectively for focused research or specialist work, not as a substitute for your own judgement.
- Maintain a consistent creative and technical direction throughout development.
- Review the actual results of delegated work individually.
- Never mark something as complete simply because it technically works.
- Never conceal shortcuts, compromises, incomplete implementations or visual defects.
- Commit validated progress regularly so development can be reviewed, recovered and continued safely.
- Maintain detailed documentation of architectural decisions, research, progress and outstanding issues.

Do not generate hundreds of assets in parallel and assume that they are acceptable.

Do not move onto another system simply because the current system has a basic implementation.

If something is not good enough, continue working on it.

I would rather have one exceptionally convincing medieval village than twenty mediocre villages.

## 3. Pre-production and Historical Research

Before beginning substantial development, establish the exact historical period and geographical region of England in which the game will take place.

Research several potential settings and explain their historical significance, geographical characteristics, available reference material and potential for interesting gameplay.

Once selected, establish a historical and visual reference document that governs the entire project.

Research:

- Historical settlements, villages, towns and their layouts.
- Surviving medieval buildings and archaeological reconstructions.
- Historical maps, manuscripts, illustrations and archaeological reports.
- Regional architectural styles and construction techniques.
- Agricultural practices, field systems and land ownership.
- Medieval English forests, vegetation and natural landscapes.
- Roads, pathways, bridges, waterways and transport.
- Clothing, armour, weapons, tools and household objects.
- Religion, social hierarchy, occupations, laws and local customs.
- Food, trade, currency and economic conditions.
- Daily routines and living conditions across different social classes.
- Regional dialects, naming conventions and historical language.
- Political circumstances and relationships between communities.

Use credible sources such as Historic England, archaeological publications, museum collections, university research, historical records and photographs of surviving structures.

Do not rely exclusively on AI-generated references, fantasy artwork, films or other video games.

Maintain a historical reference library containing:

- Source links.
- Reference photographs.
- Historical illustrations.
- Research notes.
- Relevant measurements.
- Regional and chronological information.
- Explanations of how the findings influence the game.

Distinguish between verified historical evidence, reasonable historical reconstruction and creative interpretation.

Where evidence is incomplete, document the assumptions being made.

Do not combine architecture, clothing, weapons or customs from different centuries simply because they are all considered medieval.

## 4. Custom Rust / Vulkan Game Engine

The game must be built using a custom game engine and renderer written in Rust, using Vulkan as the graphics API.

Do not use Unreal Engine, Unity, Godot, Bevy or an existing game engine.

You may use appropriate low-level libraries for Vulkan bindings, window management, mathematics, asset decoding, compression, audio and other supporting functionality.

However, the core engine and rendering architecture must be designed and implemented specifically for this project.

Research and plan:

- Engine architecture.
- Rendering architecture.
- Entity and component management.
- Scene hierarchy and world representation.
- Resource management.
- GPU memory allocation.
- Multithreaded job scheduling.
- Asset loading and streaming.
- Animation and skeletal systems.
- Physics and collision.
- Input management.
- Audio systems.
- Navigation and pathfinding.
- World persistence.
- Save and load systems.
- Debugging and profiling tools.
- Developer tooling and scene editing.
- Automated testing and visual regression testing.

Maintain a modular, reusable and well-documented architecture.

Avoid tightly coupling gameplay systems to the renderer.

Establish appropriate abstractions without unnecessarily overengineering the project.

The engine must be capable of supporting a large, detailed open world with dynamic lighting, vegetation, animated characters, complex interiors and persistent gameplay systems.

## 5. Real-Time Path-Traced Renderer

The primary rendering pipeline must be built around real-time path tracing.

Path tracing must not be an optional screenshot mode or a feature added later. It must be fundamental to how the game handles lighting, materials and environmental realism.

Do not implement a conventional rasterised renderer and describe screen-space effects or limited ray-traced reflections as full path tracing.

Research, design and implement appropriate techniques for:

- Hardware-accelerated ray tracing using Vulkan ray tracing extensions.
- Physically based material evaluation.
- Multi-bounce global illumination.
- Physically based direct and indirect lighting.
- Diffuse and specular light transport.
- Reflections and contact shadows.
- Material transmission and refraction.
- Subsurface scattering for skin and vegetation.
- Physically based atmospheric scattering.
- Volumetric lighting, fog and participating media.
- Dynamic emissive surfaces, candles, fireplaces and torches.
- Realistic exposure, HDR and tone mapping.
- Temporal accumulation.
- Spatiotemporal denoising.
- Importance sampling.
- Multiple importance sampling.
- Modern light sampling techniques, including evaluating ReSTIR.
- Dynamic acceleration structure management.
- Efficient handling of animated geometry.
- Wind-driven vegetation.
- Alpha-tested foliage and complex material surfaces.

Research relevant academic papers, technical presentations and reference implementations before selecting algorithms.

Understand the mathematical foundations, limitations, performance characteristics and visual compromises of each technique.

Do not simply implement an algorithm because it is popular.

### Lighting Accuracy

Lighting must behave consistently across the entire world.

Sunlight entering a medieval building through a small window should naturally illuminate its interior through indirect light transport.

A candle should illuminate nearby objects according to its physical intensity and material properties.

Woodland canopies should produce believable filtered lighting, leaf transmission and indirect illumination.

Wet stone, mud, water, polished metal, aged timber and cloth should respond differently to light based on their physical properties.

The renderer must support:

- Dynamic time of day.
- Changing sun position.
- Changing weather conditions.
- Overcast skies.
- Sunrise and sunset.
- Night-time environments.
- Interior and exterior lighting transitions.
- Moving light sources.
- Dynamic objects affecting indirect lighting.
- Physically believable exposure adaptation.

Do not use arbitrary ambient lighting, excessive ambient occlusion, painted shadows or artificial fill lights to conceal deficiencies in the lighting system.

### Rendering Validation

Develop dedicated rendering test scenes before constructing the full game world.

These should include:

- Controlled global illumination tests.
- Material reference spheres.
- Interior lighting tests.
- Direct and indirect sunlight tests.
- Reflection and refraction tests.
- Vegetation transmission tests.
- Dynamic lighting tests.
- Animated geometry tests.
- Dense woodland stress tests.
- Large outdoor environment tests.

Compare results against reference photographs and high-sample offline path-traced renders, including Blender Cycles where appropriate.

Maintain a high-quality reference rendering mode within the engine so that real-time approximations can be compared against converged results.

Evaluate:

- Lighting accuracy.
- Noise.
- Temporal stability.
- Ghosting.
- Disocclusion.
- Light leakage.
- Material accuracy.
- Reflection stability.
- Performance.
- GPU memory consumption.

Do not consider the renderer complete merely because it produces an attractive screenshot.

## 6. Large-Scale Rendering and Performance

The renderer must be designed from the beginning to support a detailed open world.

Research and implement appropriate techniques for:

- GPU-driven rendering and scene management.
- Spatial partitioning.
- Hierarchical acceleration structures.
- Efficient BLAS and TLAS management.
- Static and dynamic geometry separation.
- Geometry instancing.
- GPU memory residency management.
- Asynchronous asset streaming.
- Texture streaming.
- Geometry compression.
- Mesh LODs and HLODs.
- Ray-tracing-specific geometry optimisation.
- Distant vegetation representations.
- Visibility and importance-based updates.
- Efficient handling of dense vegetation.
- World chunk streaming.
- Large-world coordinate precision.

Evaluate advanced geometry virtualisation and hierarchical geometry techniques where appropriate.

Do not blindly reproduce techniques designed for rasterisation without considering their implications for path tracing.

Distant representations must preserve appropriate silhouettes, shadows, reflections and indirect lighting.

Do not allow geometry to disappear from lighting calculations simply because it is outside the camera frustum.

Evaluate modern denoising and reconstruction techniques, including optional DLSS Ray Reconstruction or other supported solutions where appropriate.

Vendor-specific features must not be required for the fundamental renderer to function.

Maintain a native rendering mode and document all reconstruction, denoising and upscaling techniques.

Measure performance using:

- Frame times rather than FPS alone.
- GPU timings for individual rendering stages.
- CPU frame times.
- GPU and system memory consumption.
- Acceleration structure build and update costs.
- Streaming bandwidth.
- Ray counts.
- Sampling efficiency.
- Denoising costs.
- Temporal stability.

Establish realistic performance targets for different hardware configurations after benchmarking the initial renderer.

Never conceal reduced resolution, aggressive upscaling, frame generation, reduced ray counts or visual compromises when reporting performance.

## 7. Visual Direction

The game must pursue photorealistic, historically believable visuals rather than a stylised or low-poly aesthetic.

Everything must belong to the same world.

Buildings, vegetation, terrain, clothing, characters, furniture, tools and environmental objects must maintain consistent:

- Physical scale and proportions.
- Material quality.
- Geometric detail.
- Texture density.
- Lighting response.
- Historical accuracy.
- Regional characteristics.
- Environmental weathering.
- Colour and material calibration.

Avoid generic medieval fantasy architecture, exaggerated proportions, repetitive procedural layouts and environments that resemble asset-store demonstrations.

Do not confuse realism with excessive dirt, darkness, desaturation or surface noise.

Medieval England should feel like a real place with natural colours, changing weather, varied materials and evidence of human occupation.

The environment should look like somewhere people genuinely lived, worked and travelled.

## 8. Blender CLI — Asset Production

Use Blender through its CLI and Python scripting interface to create detailed, production-quality 3D models.

Blender must be treated as a proper asset production pipeline, not simply a means of generating primitive geometry.

For every significant asset:

1. Research its historical purpose, construction and appearance.
2. Collect suitable photographic and archaeological references.
3. Establish accurate dimensions and proportions.
4. Plan its geometry, construction and material composition.
5. Create the model in Blender.
6. Develop appropriate UV layouts and physically based materials.
7. Render the asset from multiple angles and distances.
8. Visually inspect the actual rendered output against the references.
9. Correct inaccuracies and visual deficiencies.
10. Export the asset through the production pipeline.
11. Validate the asset inside the custom Rust/Vulkan renderer.
12. Approve it only after it satisfies all quality requirements.

Preserve editable Blender source files, generation scripts, textures and reference documentation.

Develop reusable Blender tools where appropriate, particularly for historically accurate construction methods and recurring asset categories.

Use Blender Cycles to establish reference renders for material and lighting validation.

Ensure that materials are correctly translated into the custom engine rather than assuming Blender shader graphs will automatically behave identically.

Do not use image wrapping, photographic billboards or texture projection as substitutes for properly modelling significant three-dimensional objects.

Do not use primitive shapes with noisy textures to disguise insufficient geometry.

Do not create assets that only look convincing from one camera angle.

Models must remain convincing when inspected closely, viewed from different angles and placed under different lighting conditions.

## 9. Mandatory Individual Asset Quality Gates

Every asset must pass an individual quality gate before being accepted into the production asset library.

There are no exceptions for procedurally generated assets, imported assets or assets created by subagents.

Each asset must be assessed against:

- Historical accuracy.
- Reference fidelity.
- Silhouette and proportions.
- Geometric quality.
- Surface and material realism.
- Texture quality.
- Physical scale.
- Construction plausibility.
- Close-up appearance.
- Appearance from multiple angles.
- Appearance under different lighting conditions.
- Appearance within the game environment.
- Path-traced lighting behaviour.
- Technical correctness and performance.
- Consistency with previously approved assets.

Render and visually inspect every asset individually.

Do not approve entire batches based on a small sample.

Maintain an asset registry with the following statuses:

- Planned
- Researched
- In production
- Awaiting review
- Rejected — requires revision
- Approved

Each asset should have a documented review containing its references, rendered previews, identified deficiencies and approval justification.

Rejected assets must not appear in the production game.

Automated validation can supplement visual inspection, but it cannot replace it.

Low-poly assets are not acceptable as final, close-range production assets.

Optimised LODs, simplified distant geometry and impostors are permitted at appropriate viewing distances, provided their transitions preserve visual quality and their interaction with path-traced lighting is appropriately handled.

Do not use polygon count alone as a quality metric. The actual appearance, construction accuracy and material behaviour are what matter.

## 10. Vegetation — TreeGen Studio

You may use my existing TreeGen Studio project to generate vegetation and natural environmental assets.

Repository:
https://github.com/SamG-Coder/ProcThreeTree

Studio:
https://samg-coder.github.io/ProcThreeTree/

Research which species would realistically have existed in the selected region of medieval England during the chosen historical period.

Consider:

- Native trees and woodland composition.
- Hedgerows and field boundaries.
- Shrubs, grasses, ferns and wildflowers.
- Historically appropriate agricultural crops.
- Managed woodland.
- Coppicing and pollarding.
- Woodland grazing.
- Seasonal variation.
- Soil, moisture and terrain conditions.
- Tree age and growth patterns.
- Environmental damage.
- Competition between plant species.
- Historical land management practices.

Do not simply select random trees from the catalogue.

Every generated vegetation asset must pass the same individual quality gate as manually created Blender assets.

Compare individual species against real-world photographic and botanical references.

If a TreeGen species does not adequately match its real-world reference, improve the generation parameters or underlying generator before accepting it.

Integrate TreeGen geometry and materials into the Rust/Vulkan engine through a properly designed asset pipeline.

Ensure that vegetation supports:

- Physically believable leaf transmission.
- Accurate bark and foliage materials.
- Wind animation.
- Branch movement.
- Appropriate shadows.
- Indirect lighting.
- Seasonal changes.
- Geometry instancing.
- Appropriate acceleration structure updates.
- Efficient distant representations.

Use appropriate LODs, branch cards and impostors for distant vegetation without sacrificing close-range realism.

Evaluate how these representations behave under path-traced lighting, particularly when viewed through reflections, when casting shadows or when contributing to indirect illumination.

Do not assume that a vegetation asset is acceptable simply because it was generated by TreeGen.

## 11. Buildings and Architecture

Buildings must be researched and constructed according to the actual architectural methods of the selected period and region.

Consider how each building would have been physically constructed, maintained and occupied.

Model appropriate:

- Timber framing and structural joinery.
- Wattle and daub.
- Stonework and mortar.
- Thatch and other historically appropriate roofing.
- Foundations and drainage.
- Doors, shutters and windows.
- Hearths, chimneys and ventilation.
- Interior structural elements.
- Furniture and household possessions.
- Workshops, barns, stables and storage areas.
- Churches, manor houses and defensive structures.
- Fences, gates and property boundaries.
- Wells, ovens and other communal infrastructure.

Avoid constructing buildings as simple boxes with medieval-looking textures.

Buildings should have believable interiors, structural thickness, functional layouts and evidence of occupation.

Understand how structural elements connect and support each other.

Research the actual construction process of each building type.

Weathering must reflect how materials actually deteriorate, including moisture exposure, smoke, foot traffic, repairs and age.

Interior objects must be appropriate to the wealth, occupation and social standing of the occupants.

Do not fill every house with identical furniture and decorations.

Buildings must be visually inspected both individually and within their surrounding settlement.

## 12. Landscape and World Design

The landscape must resemble medieval England, not a generic procedural fantasy world.

Research the geographical characteristics of the selected region, including elevation, geology, waterways, vegetation, agricultural land and historical settlement patterns.

Where appropriate, use historical maps, modern elevation data, archaeological evidence and geographical research to inform the terrain.

Do not assume that modern England's landscape accurately represents its medieval counterpart.

The world should contain believable transitions between:

- Villages and settlements.
- Agricultural fields.
- Managed woodland.
- Ancient woodland.
- Pastures and commons.
- Rivers and streams.
- Wetlands.
- Roads and footpaths.
- Estates and religious grounds.
- Orchards and gardens.
- Quarries and other appropriate working landscapes.

Settlement placement must have a reason.

Consider access to water, agriculture, trade, terrain, defensive requirements, land ownership and existing routes.

Do not randomly scatter buildings, rocks and vegetation across a heightmap.

Terrain generation must account for:

- Natural erosion.
- Water drainage.
- Soil composition.
- Geological characteristics.
- Agricultural activity.
- Human and animal movement.
- Historical land use.
- Seasonal changes.
- Vegetation distribution.

Roads and pathways must reflect their actual use, including foot traffic, carts, horses, drainage and weather.

The world should contain subtle evidence of occupation, maintenance and activity.

Every environment should tell a believable story about how the land has been used over generations.

## 13. Characters, Clothing and Animation

Characters must meet the same quality standards as environmental assets.

Research historically appropriate:

- Clothing construction.
- Fabrics and dyes.
- Footwear.
- Hairstyles and grooming.
- Armour and equipment.
- Occupational clothing.
- Social distinctions.
- Personal possessions.
- Physical labour and movement.

Develop believable character proportions, facial features, skin materials and animation.

Clothing must reflect how garments were constructed, layered, worn, repaired and maintained.

Do not create modern-looking clothing with medieval textures.

Avoid generic fantasy costumes and exaggerated armour.

Animation must account for:

- Body weight.
- Balance.
- Momentum.
- Equipment weight.
- Terrain interaction.
- Physical effort.
- Fatigue.
- Object interaction.
- Clothing and equipment restrictions.

Develop appropriate inverse kinematics and animation blending.

Characters should interact physically with the environment rather than performing disconnected animations.

When a character picks something up, opens a door, sits down, works at a bench or handles a tool, the movement should correspond to the actual object and its physical properties.

Visually inspect animations from multiple angles and under different gameplay conditions.

## 14. Story, Dialogue and Historical Language

If you develop an original story, ground it in the political, economic, religious and social circumstances of the selected historical period.

Characters must behave according to their individual backgrounds, occupations, beliefs, education, social status and personal experiences.

Research historical English speech, surviving correspondence, court records, literature and other contemporary written sources.

Understand the distinction between Middle English, regional dialects, Anglo-Norman French, Latin and later forms of English where relevant to the selected period.

Dialogue should be understandable to a modern English-speaking audience while retaining historically appropriate vocabulary, expressions, social conventions and sentence construction.

Do not simply insert archaic words into modern dialogue.

Do not assume that Shakespearean English is representative of medieval English.

Avoid:

- Modern slang and contemporary expressions.
- Modern corporate or therapeutic language.
- Generic fantasy dialogue.
- Excessive theatrical Shakespearean speech.
- Repetitive AI-generated sentence structures.
- Overuse of contrast constructions such as “It is not X, but Y.”
- Artificially symmetrical or rhythmic phrasing, including repetitive CIN/SIN-style patterns.
- Formulaic sentence construction.
- Excessive rhetorical flourishes.
- Predictable three-part sentence patterns.
- Characters constantly explaining their motivations or the historical setting.
- Every character speaking with the same vocabulary and cadence.
- Dialogue that sounds like modern people pretending to be medieval.

Dialogue should feel like something an actual person of that time and social standing might have said.

A blacksmith, priest, nobleman, farmer, merchant and travelling labourer should not speak identically.

Consider how people addressed their social superiors, family members, strangers, employers and religious authorities.

Characters should possess individual beliefs, personalities, motivations and limitations.

They should not all share the same modern understanding of morality, society or politics.

However, do not reduce medieval people to simplistic stereotypes.

Distinguish between historically attested language and reconstructed dialogue. Do not present invented expressions as verified historical speech.

Review and revise dialogue individually, including reading conversations aloud to identify unnatural patterns.

Do not generate hundreds of conversations and accept them without editorial review.

The story should emerge naturally from the world and its inhabitants rather than forcing modern storytelling conventions onto medieval society.

## 15. Gameplay and Simulation

Take inspiration from Kingdom Come: Deliverance's grounded approach to gameplay.

Potential systems include:

- Historically grounded melee combat.
- Archery.
- Equipment weight and physical encumbrance.
- Clothing and layered armour.
- Hunger, fatigue, injuries and recovery.
- Horse riding and transport.
- NPC occupations and daily schedules.
- Local economies and trade.
- Reputation and social standing.
- Crime, witnesses and historical justice.
- Agriculture and craftsmanship.
- Religious observances and community events.
- Weather and seasonal changes.
- Exploration and environmental interaction.
- Hunting and gathering.
- Food preparation and preservation.
- Equipment maintenance and repair.
- Property ownership and access.
- Social relationships.
- Settlement activity and persistence.

Do not implement all these systems simultaneously.

Establish a coherent gameplay foundation and validate each system individually before expanding its scope.

Systems should interact meaningfully rather than existing as disconnected demonstrations.

NPCs should have believable reasons for their actions.

A farmer should not simply follow an arbitrary animation schedule. Their activities should correspond to their occupation, available resources, weather, time of day and agricultural requirements.

Develop simulation levels that allow nearby characters and environments to behave in detail while maintaining meaningful persistence for distant areas.

Avoid unnecessary simulation complexity where it does not contribute to gameplay or world consistency.

## 16. Audio and Environmental Atmosphere

Audio must contribute to the physical realism of the world.

Research historically and environmentally appropriate sounds.

Develop:

- Spatial audio.
- Interior and exterior acoustic differences.
- Environmental reverberation.
- Sound occlusion.
- Footsteps based on surface materials.
- Clothing and equipment movement.
- Wind through different vegetation types.
- Wildlife appropriate to the region.
- Agricultural and workshop sounds.
- Settlement activity.
- Weather and water sounds.
- Fire and environmental interactions.

Avoid excessive ambient music that conceals weak environmental audio.

The world should remain convincing when the player stands still and listens.

Music, where used, should be researched and appropriate to the setting and intended atmosphere.

## 17. Development Tools and Documentation

Develop the tools necessary to maintain the quality of the project over time.

These should include:

- Asset inspection tools.
- Material preview environments.
- Scene inspection and editing tools.
- Terrain editing tools.
- Vegetation placement tools.
- Lighting debugging tools.
- Path tracing diagnostics.
- GPU profiling.
- Animation inspection.
- Collision visualisation.
- Navigation visualisation.
- Asset dependency tracking.
- Historical reference tracking.
- Asset approval tracking.
- Visual regression testing.

Maintain clear documentation covering:

- Engine architecture.
- Renderer architecture.
- Rendering algorithms and research.
- Asset production standards.
- Blender CLI workflows.
- TreeGen integration.
- Material conventions.
- Historical research.
- Gameplay systems.
- Performance benchmarks.
- Known limitations.
- Outstanding work.

Documentation must reflect the actual implementation rather than planned or imaginary functionality.

Maintain a project roadmap and update it as research and implementation reveal new requirements.

## 18. Production Milestones

### Phase 1 — Research and Pre-production

Establish:

- The historical period.
- The geographical region.
- The historical reference library.
- The creative direction.
- The visual quality standards.
- The engine architecture.
- The path tracing research and architecture.
- The asset production pipeline.
- The development roadmap.
- The initial performance targets.

Produce a comprehensive development plan before beginning large-scale implementation.

### Phase 2 — Engine and Renderer Foundation

Develop the foundational Rust/Vulkan engine and path-traced rendering pipeline.

Establish:

- Vulkan initialisation and resource management.
- Ray tracing acceleration structures.
- Physically based material evaluation.
- Direct and indirect lighting.
- Camera and input systems.
- Geometry and texture loading.
- Temporal accumulation.
- Denoising.
- HDR and exposure.
- Basic scene management.
- Rendering diagnostics.
- Reference rendering mode.

Create controlled test environments and compare the renderer against offline reference renders.

Do not move into large-scale environmental production until the renderer demonstrates sufficient correctness and stability.

### Phase 3 — Asset Production Pipeline

Establish:

- The Blender CLI workflow.
- The material pipeline.
- Asset export and import.
- TreeGen integration.
- Rendering validation.
- The asset registry.
- Individual asset quality gates.

Produce a small collection of exceptionally detailed benchmark assets.

These should include representative examples of architecture, furniture, tools, vegetation, clothing and natural materials.

These assets will establish the minimum acceptable quality for subsequent production.

### Phase 4 — Environmental Vertical Slice

Create a small but exceptionally detailed playable environment containing:

- A historically accurate English settlement.
- Fully modelled buildings and interiors.
- Surrounding farmland.
- Woodland and hedgerows.
- Roads and pathways.
- Historically appropriate environmental objects.
- Dynamic path-traced lighting.
- Realistic weather and atmosphere.
- Environmental audio.
- Appropriate terrain and vegetation streaming.

The environment must be convincing from ground level, inside buildings and when viewed from a distance.

Test it during different times of day and weather conditions.

Inspect the environment as a player would, including walking close to objects, entering buildings, looking into corners and examining materials.

Do not expand the world until this vertical slice meets the established visual, technical and historical standards.

### Phase 5 — Characters and Interaction

Develop historically appropriate characters, clothing, animation, NPC behaviour and environmental interaction.

Validate character quality against the environment.

Establish believable physical interactions and character movement.

### Phase 6 — Gameplay Foundation

Introduce core gameplay systems individually, test their interactions and establish a cohesive playable experience.

Validate that gameplay systems support the intended historical setting and immersion.

### Phase 7 — Narrative and World Expansion

Expand the world, introduce additional settlements, develop characters and quests, and integrate historically grounded narrative content.

Expansion must not reduce the established quality standards.

Continue applying individual asset quality gates and environmental reviews throughout production.

## 19. Continuous Review and Quality Assurance

At the end of every milestone:

- Inspect actual rendered screenshots.
- Inspect gameplay recordings where appropriate.
- Compare results against real-world references.
- Compare path-traced lighting against high-quality reference renders.
- Test the environment from a player's perspective.
- Inspect individual assets.
- Identify visual inconsistencies and deficiencies.
- Review historical accuracy.
- Measure performance and memory usage.
- Review temporal stability and rendering artefacts.
- Review code quality and architecture.
- Document outstanding problems.
- Correct significant deficiencies before proceeding.

Do not rely solely on successful builds, automated tests or your own descriptions of what has been implemented.

The actual visual and playable results are the primary evidence of quality.

Maintain visual regression tests using consistent camera positions, lighting conditions and rendering configurations.

Where changes improve performance but reduce visual quality, document the trade-off and provide before-and-after comparisons.

Do not silently reduce the established quality standards to make development easier.

## 20. Non-Negotiable Requirements

- Custom Rust game engine.
- Vulkan rendering API.
- Real-time path tracing as the primary rendering pipeline.
- Blender CLI for detailed asset production.
- Historically researched medieval English setting.
- Photorealistic visual direction.
- No low-poly close-range production assets.
- No generic fantasy environments.
- No image wrapping as a substitute for proper modelling.
- No unreviewed batch-generated assets.
- Individual asset quality gates.
- Actual visual inspection of generated assets.
- Historically grounded dialogue and character behaviour.
- Consistent architecture, vegetation, landscape and materials.
- No uncontrolled agent swarming.
- No concealed shortcuts or misleading claims of completion.
- Regular commits and accurate documentation.
- Quality before quantity.
- Research before implementation.
- Validation before expansion.

## Final Instruction

Treat this as a serious game production, not a benchmark, technology demonstration or one-shot generation exercise.

You are not being evaluated on how quickly you can finish, how many files you can generate, how many agents you can launch or how many features you can claim to have implemented.

You are being evaluated on historical authenticity, visual quality, rendering accuracy, technical craftsmanship, consistency, immersion and attention to detail.

Take your time.

Research thoroughly. Look at real references. Question your own decisions. Inspect your work. Reject inadequate results and improve them.

Do not confuse complexity with quality.

Do not confuse successful compilation with successful implementation.

Do not allow the quality standards to deteriorate as the project grows.

Begin with research and pre-production. Establish the historical setting, investigate the rendering architecture and create a comprehensive production plan.

Do not immediately start generating the entire game.

Build the foundations properly and continue iterating until the results genuinely meet the intended standard.