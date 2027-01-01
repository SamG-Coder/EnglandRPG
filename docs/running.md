# Build and run EnglandRPG

[Overview](../README.md) · [First build](#first-build) · [NVIDIA DLSS](#nvidia-dlss) · [Village](#village) · [Graphics](#graphics) · [Lighting studio](#lighting-studio) · [Guided walk and studies](#guided-walk-and-studies)

## Prepare a build

The Windows build generates the village, trees and material maps locally. The repository includes the scene generators, source data and small test scenes. The launchers look for the resulting files under `out`. A complete local build occupies about 3.3 GiB there. Allow extra space for Cargo, the tools and the temporary copy of a scene during rebuilding.

### Requirements

| Component | What the build uses |
|---|---|
| Windows x64, PowerShell 7 and an NVIDIA RTX GPU | Vulkan 1.2 with hardware ray queries, acceleration structures, buffer device addresses and DLSS Super Resolution. **Tested only on a GeForce RTX 5080** with driver 616.64. Memory use depends on resolution and scene. |
| Rust and MSVC | Rust (tested on 1.95), the `x86_64-pc-windows-msvc` toolchain, Visual Studio C++ build tools and the Windows SDK. |
| [Vulkan SDK](https://vulkan.lunarg.com/sdk/home#windows) | `VULKAN_SDK`, the Vulkan headers, `glslc`, `spirv-opt` and `spirv-val`. Open a new terminal after installing. |
| [NVIDIA DLSS SDK 310.9.1](https://github.com/NVIDIA/DLSS/tree/374959484e79a640feaba44c93ac8cfb0a03f5b5) | The NGX headers, x64 development library and [signed Windows Super Resolution runtime](#nvidia-dlss). Game views default to DLSS 4.5 Quality. |
| [NVIDIA Streamline 2.14.16](https://github.com/NVIDIA-RTX/Streamline/releases/tag/v2.14.16) | Optional for [Reflex and Frame Generation](#reflex-and-frame-generation). Unpack the SDK in `out\sdk\streamline-2.14.16` for automatic detection or pass `-StreamlineSdk` to the build script. |
| [BlenderCLI](https://github.com/SamG-Coder/BlenderCLI) | Extract the full Windows x64 release into a writable directory. Use its `blender.exe`, which accepts Python entry points directly. It supplies Python, NumPy and Blender’s geometry tools. |
| Village only | Git, Node.js (tested on 24), npm and a [TreeGen Git checkout](https://github.com/SamG-Coder/ProcThreeTree). The exporter uses both the source and editor modules. |

### First build

Run PowerShell 7 from the EnglandRPG root. Adjust the example paths to point at your local SDK, NVIDIA release runtime and BlenderCLI installation. Set them again if you open a new shell.

~~~powershell
$env:DLSS_SDK = 'D:\SDKs\DLSS'
$runtime = Join-Path $env:DLSS_SDK 'lib\Windows_x86_64\rel\nvngx_dlss.dll'
$blender = 'D:\BlenderCLR\install\blender.exe'
~~~

Some SDK installs omit the runtime. In that case set `$runtime` to the actual location of your signed NVIDIA Super Resolution DLL. The build checks it before invoking Cargo.

For the village, prepare TreeGen once. If you already use a compatible checkout, set `$trees` to its directory and skip the clone. The commands below put the reviewed [2.19.1 revision](https://github.com/SamG-Coder/ProcThreeTree/tree/5df8658d11978d37c63622b7d07b191880ef7ec1) beside EnglandRPG.

~~~powershell
$trees = Join-Path (Split-Path -Parent $PWD.Path) 'TreeGen'
git clone https://github.com/SamG-Coder/ProcThreeTree.git $trees
git -C $trees checkout --detach 5df8658d11978d37c63622b7d07b191880ef7ec1
npm.cmd --prefix $trees ci
~~~

Build the village, check its geometry and placements, then start a walk.

~~~powershell
.\tools\prepare.ps1 -BuildSet Village -DlssRuntime $runtime -Blender $blender -TreeGen $trees
.\Village.cmd
~~~

A build translates only the shaders whose text has changed. If you work in several checkouts, set `ENGLANDRPG_SHADER_STORE` to one directory for all of them, and each shader is translated once.

The village opens at 1600 × 900 on the first run and remembers settings you apply. For [1440p and the gallery settings](#graphics), use `.\Village.cmd --fullscreen --width 2560 --height 1440 --dlss quality --dlss-model m`.

For a smaller first build, the studio only needs the renderer toolchain and BlenderCLI. It works without Node or TreeGen.

~~~powershell
.\tools\prepare.ps1 -BuildSet Studio -DlssRuntime $runtime -Blender $blender
.\Studio.cmd
~~~

### Build sets

| `-BuildSet` | Assets prepared | Launch |
|---|---|---|
| `Village` | Walkable site, surfaces, trees, woodland placements and audits | [Village.cmd](../Village.cmd), [Rain.cmd](../Rain.cmd) or the [optional bank test](#neural-rendering) |
| `Studio` | Two light panels, shutter, movable vessel, material samples and a wood fire | [Studio.cmd](../Studio.cmd) |
| `Studies` | Jug, opening and alternate placement studies | [Walk.cmd](../Walk.cmd) or [Inspect.cmd](../Inspect.cmd) |
| `Engine` | Rebuilds the executable and checks the DLSS runtime. Keeps existing scenes. | Any previously prepared scene |
| `All` | Default when the flag is omitted. Prepares every set. | All prepared scenes |

The [preparation script](../tools/prepare.ps1) builds a locked release. Add `-Offline` for cached Cargo dependencies. Add `-Review` to create a separate copy in `out\review`. Launch a review village with `.\out\review\EnglandRPG.exe --village`. Close the copy you are rebuilding first.

Preparation stages the selected scenes before it replaces the installed files. If a file is missing, empty or linked at the destination, preparation stops before installation. If an install operation fails, the script attempts to restore the previous files and reports any backup it could not restore. Keep the game closed until the script finishes. This recovery covers caught file errors. It cannot protect against a power loss during installation.

Run `.\tools\test_prepare.ps1` to check installation and rollback in a temporary directory without launching the game or using the SDKs.

### NVIDIA DLSS

The interactive renderer requires **NVIDIA DLSS Super Resolution**. Download the [tested DLSS SDK 310.9.1](https://github.com/NVIDIA/DLSS/tree/374959484e79a640feaba44c93ac8cfb0a03f5b5) from NVIDIA. Its [Windows x64 release folder](https://github.com/NVIDIA/DLSS/tree/374959484e79a640feaba44c93ac8cfb0a03f5b5/lib/Windows_x86_64/rel) contains the signed `nvngx_dlss.dll` **310.9.1.0** used for the [gallery](images/README.md#camera-settings). The [preparation script](../tools/prepare.ps1) checks the signature and requires version **310.5.0.0 or newer**. If DLSS fails to initialize, the game stops and reports the error.

| File | Where it belongs | When you need it |
|---|---|---|
| `include\nvsdk_ngx_helpers_vk.h` and `lib\Windows_x86_64\x64\nvsdk_ngx_d.lib` | Under the SDK root set in `DLSS_SDK` | Building the engine |
| `nvngx_dlss.dll` | Pass the signed file to `-DlssRuntime`. The script installs it in `out\dlss`. | All interactive views and gallery captures |
| `nvngx_dlssd.dll` | Beside `nvngx_dlss.dll` | Optional Ray Reconstruction |
| `nvngx_dlssnr.dll` | See [Neural Rendering](#neural-rendering) for the search path. | Optional experiments including [Bank.cmd](../Bank.cmd) |

Without `-DlssRuntime`, the script checks the build’s `dlss` directory first. For a new installation it looks in `bin\x64` of the selected Streamline SDK or in `lib\Windows_x86_64\rel` of a standalone DLSS SDK.

## Village

Start at the open gate on West Row. The house is on the right. From the lane follow the wheel tracks downhill towards the oven, church and pond, or walk uphill towards the North Manor barn. [Site notes](engineering/holding/README.md) describe the reconstruction, its measured extent and known omissions.

Press **Esc** to pause and release the mouse. **Options** opens the display, graphics, audio and mouse settings. Esc backs out of a page. **Quit to desktop** asks for confirmation.

### Compass

A strip at the top of the picture shows where he looks and, below its line, what waits for him. Whoever looks towards a sign reads its name and how far it is. If the thing is in another place, the sign shows the road there. Something behind him waits at the edge, on the side of the shorter way round. The strip goes in a fight and while somebody speaks.

| Sign | What it is |
| --- | --- |
| **M**, gold | The story goes on there |
| **F**, blue | Somebody has asked him for something |
| **J**, green | The work that he has taken on, from three hours before it begins |
| **L**, red | Money that he owes, in the last two weeks |
| **H**, linen | Home |

### Map

**M** opens the map: the country round York, the land at Loch Ness, and the road between them. Space turns to the next skin, M or Esc closes it. A red arrow shows where he is and where he looks, and the signs of the compass lie where the things are that wait for him. Point at one of them with the mouse to read its name. The two lines at the foot can be clicked. [docs/history/map.md](history/map.md) says after which maps of the time it is drawn, and [tools/map](../tools/map) draws it anew when the land changes.

### Compass

The strip at the top of the picture shows where something waits for him. **M** in gold is the story, **F** in blue somebody who asks him for a favour, **J** in green his work, **L** in red what he owes, and **H** his bed. The name stands below a sign when he looks towards it.

It shows nothing before he can know of it. Somebody has told him, or he has the one who wants to speak with him before his eyes: 60 metres away by day, 12 in the dark. Until that one has said what he is called there is only a word for him, such as "A carter". Each talk says in its file what it is (`kind`) and how he has heard of it (`known`). What waits for him without a talk stands in `assets/story/steps.json`, and only things that can really be done.

### Xbox controller

On Windows the game takes the first XInput controller it finds. It checks one slot every two seconds, so a new connection can take up to eight seconds. The first button in play takes the mouse. If that button is RT, let go and press again to strike. Hints and the Keys page follow the last device used.

| In play | What it does |
| --- | --- |
| Left stick | Walk or steer. Push farther to walk faster. Pull back to stop a horse and hold to step back. |
| Hold LB or click the left stick | Run or ride faster. A click lasts until the stick returns to the centre. |
| Right stick | Look round. Click to lock on or let go. |
| RT | Strike or work. Hold for a heavy blow. Move the right stick before or during the pull to choose the side of the blow. |
| LT | Guard. |
| A | Use what is before you, say yes, get on or get off. In free flight A rises and B descends. |
| X | Interact as with the X key. Hold for work. |
| Y | Draw or put away the sword. Hold to give up. |
| B | Say no. |
| RB | Take or put away the torch. |
| D-pad up and down | Zoom in and out. |
| D-pad right | Choose how long to wait. A or X confirms. |
| D-pad left | Look at the map. After a fall get up, and in the practice fight or the working week begin again. |
| Back | Open the pack. |
| Start | Pause and open the menu. |

While he speaks with somebody, **A** or **X** goes on to the next line and takes an answer, the D-pad or the left stick goes through the answers, and **B** breaks off.

On the title screen and on pages, use the D-pad or left stick to move, **A** to choose and **B** to go back. Left and right change a setting or slider. **LB** and **RB** turn tabs or page through saved games. **Start** also chooses on the title screen and goes back in the pause menu. In the pack, **A** or **X** uses the selected thing, **LT** drops it, the right stick turns the figure and **Back** closes the page.

### Third-person walk

Prepare the Village and [fit the resident](../tools/people/README.md#play-in-third-person) once. Run [ThirdPerson.cmd](../ThirdPerson.cmd) for 2560 × 1440 borderless fullscreen, DLSS Quality, Preset M, Ray Reconstruction off and Neural Rendering off. [Reflex and Frame Generation](#reflex-and-frame-generation) use the same defaults and saved choices as the first-person viewer.

**WASD** steers relative to the camera. Hold **Shift** while moving to run. Click to capture the mouse, move it to orbit, scroll to zoom and press **Tab** to release it. Looking around while stationary leaves the character in place. The camera pulls in near walls, roofs, gates, trunks and rising ground. Fine foliage can pass between you and the character. Use **Esc → Viewpoints** to move to another part of the village.

To use another prepared walking fit, pass its manifest directly to the engine.

~~~powershell
.\out\EnglandRPG.exe --village --third-person --resident out/people/player/resident.json
~~~

### The working week

Four days in September 1368 with two or more fitted residents. The smith has William's sword, and he earns the price back by carrying dough to the common oven. It lasts about ten minutes. What it stands for and what is left out is in [work and prices](story/work.md#the-first-playable-piece).

~~~powershell
.\out\EnglandRPG.exe --village --third-person --resident out/people/player/resident.json --opponent out/people/second/resident.json --work
~~~

**X** lifts and sets down the trough, swings the gate, pays the smith and hurries the lines in the dark. **R** begins the day again. Nobody can start a fight during the week. The viewpoints, the guided walk and flying are switched off.

The opponent plays the smith. `--neighbour FILE` adds somebody who only lives there, up to two of them, first Alan and then Richard. He looks at whoever comes near, turns round to somebody who stays and has something to say each day. It works in the Village without `--work` too, where he keeps his place beside the lane and says nothing. Everybody has to be [fitted with `--walk`](../tools/people/README.md).

### The living village

One place that goes on by the clock, with everything the player has kept in a file. It is being built. [What is meant to work and who builds it](production/systems.md) says how far it is.

~~~powershell
.\out\EnglandRPG.exe --village --live out/people/cast.json
~~~

The program has no console of its own. In PowerShell, add `| Out-Host` to a line to see what it writes and to wait until it ends.

The cast names the fitted men, eight at the most. The first is the player, and the others live there and can all fight him. The paths are seen from the file.

~~~json
{ "version": 1, "men": [
  { "who": "william", "body": "player/resident.json" },
  { "who": "nicholas", "body": "second/resident.json" }
] }
~~~

`"yard": "../yard/yard.json"` beside the men builds [le Stable](engineering/holding/stable.md#make-it-again) at the south of the lane: a cottage and a stable under one roof, a yard, a close and a shelter with a cart. Without that line there is only grass in its place. `"beasts": [ { "who": "bay", "body": "horse/pony/horse.json" } ]` lets horses stand there, three at the most: `bay`, `brown` and `grey`. `grey.json` and `brown.json` in the same folder are the same pony in other coats. `python tools/beasts/make.py out/horse/work body flat paint small hair tack=out/people/player pack` makes all three from the numbers in [`tools/beasts`](../tools/beasts/pony.py) and puts them into `out/horse/pony`. With `BEAST_CARD=1` that takes about two and a half minutes. `tack` borrows leather, linen and wool from a fitted man. By day they stand at the rail and in the close, and at night in their stalls. They breathe and listen, and **X** takes one by the halter to lead it, ties it to a ring of the rail or lets it go. The horses belong to John Carter and Henry Rogerson, and leading one off that he has not bought is a theft. A horse that wears a saddle can be [ridden](engineering/people/horse.md): **X** at the saddle, **Shift** for the trot and the canter. [How they are made](engineering/people/horse.md). `"rooms": "../rooms/wharram.json"` puts [paint, images and gear](engineering/holding/church.md#what-stands-and-hangs-in-it) into St Martin's.

**X** uses what is before him, **I** shows what he has, **Z** draws the sword and puts it away and **L** takes the torch. **X** and **N** are yes and no when somebody asks him something. **T** asks how long to wait, first an hour, then sunrise, noon, sunset or midnight in the order in which they come. **X** waits, and walking away ends it. With the sword in his hand the left button of the mouse strikes and the right one guards, as in a fight. He walks and runs in it as at any other time, and only while he stands do his feet keep the guard. With empty hands a click is a [blow with the fist](engineering/fists.md), one hand after the other. Held down it becomes a heavy one that goes when he lets go, and moving the mouse to one side meanwhile makes a hook from there. The right button brings his forearms before his face. [Whoever he faces](../tools/combat/README.md#in-the-village) stands against him. **Z** held for half a second lays the sword down and shows his empty hands, and then he is not hurt any more. **Esc → Keys** lists them all. An hour takes four minutes. The village is saved in `parish.json` beside the settings when he has waited or slept, when the menu opens and on quitting, and he goes on where he stood. Delete that file to begin on the first morning again. `--live-state FILE` goes on from another file and saves there.

**X** before somebody who has nothing to sell just then begins a talk. The [picture](engineering/speech.md) leaves his back and shows whoever speaks, and what he says stands below. **X** goes on to the next line. When it is his turn the answers stand below each other: the arrows or **W** and **S** go through them, **X** takes one, and so do **1** to **5**. **N** breaks off, and a fight or somebody who is called away ends it at once. Some talks belong to [the story](story/README.md) and are remembered. Some people come up to him with what they have to say.

He has a torch that is not lit. Near a hearth **X** lights it, and **L** puts it out on the ground and away again. It burns for an hour, and a downpour puts it out. In a fight **L** lets it fall, and **X** takes it up from the ground.

The other men of the cast have their own day. Nicholas lodges in the north house and works in its yard beside the lean-to, and Alan lodges in the south house and helps with the harvest until Michaelmas, 29 September. After that the reapers have other work in their yards, the fields and the barns. They get up and eat by the sun, work under a roof when it rains, go to church on Sundays and feasts, and lie down at night. They open the yard gate with a hand on its rail and shut it behind them, step aside for each other and for the player, and wait where somebody blocks the only way. Whoever is at work gives him a glance and no more. A man turns round when he is spoken to: **X** asks anybody who is awake what he is about, and he answers with a line that fits the hour, his work or his way, or tells where somebody else is to be found. Two men of the lord guard the barn of the North Manor by day and by night. They let nobody in, and after dark nobody near it. They have no bodies yet, so nobody stands there unless the cast names somebody as `philip-spynk` and `edmund-tuke`. Everybody else of the parish is somewhere at every hour too, but only a fitted man can be seen. All these hours are invented.

Until Michaelmas some of them keep watch in the lane with lanterns from dusk until dawn. They greet whoever carries a light and no sword. Everybody else they ask who he is and send home, and whoever stays or comes back is kept until it is light. **X** answers and goes along, **N** says nothing or refuses. Every sixth night is his own turn, and then nobody minds his sword.

Near a stool **X** takes him there and sits him down, and **X** gets him up again. On a bed he lies down. There **X** lets him sleep until morning and **W** gets him up. He can sit with a torch in his hand, but it goes out before he lies down, because the bed is straw. A sword at his side he lays aside until he stands again, and with one in his hand he does neither. This works with both stools and the bed in his mother's house, the stool and the bed in the south house, and the stool, the low seat and the bed in the north house. In the east house nobody can sit or lie down yet.

**I** opens a [small book of parchment](history/books-and-tallies.md), drawn in the hand of the maps, and he stands beside it. It has seven leaves: clothes from the skin outwards, arms, other things, the day, his work, debts, and his skills. Everything has its picture, with the holes, the rust or the bites that it has, and what he has on him has a red line round it. The chosen thing is drawn large on the right, with what state it is in, whose it is, who here would buy or mend it and for how much, and what **X** does with it. The leaf of the day shows how far the sun has gone, who hires, what waits for him, and the next two weeks with the feasts in red. [`tools/book`](../tools/book) draws the book, and `src/menu/book/today.rs` says what the leaf of the day can hold. The mouse or **W** and **S** choose a thing, **X** or a click puts it on or takes it off, and the left and right arrow change the list. **Q** or the right mouse button puts it on the ground before him, where **X** picks it up again. For anything that lies about he goes near, bends down or leans over the table, and closes his right hand round it. Food and drink stay in his hand, a sword goes to his side if none hangs there, and everything else into the front of his cote. Walking away before he is there calls it off. **A** and **D** turn him round, and so does the mouse held on the picture. The world stands still until **I** or **Esc** closes the page.

His sword hangs in a scabbard on the belt over his shirt. A sword without a scabbard goes bare through a loop on that belt, and without a belt none hangs at his side. When he sits or lies down it lies on the floor beside him. [One for two hands](history/long-sword.md) hangs flatter. He draws it like any other, and his left hand joins the right one on the handle as soon as it lets the scabbard go. Then he strikes and guards with both. With a torch in his left hand, or with a badly hurt left arm, he has to do with one, and is slower.

Bread, cheese and ale go into his right hand and the page closes. Then **X** brings them to his mouth for a bite or a draught, standing, walking or on a stool, and there **W** gets him up. Before a seat or a bed that he looks at, **X** lets him sit or lie down first. He chews before he takes the next bite, and he does not eat while he runs or fights. What he holds goes back into the pack when he draws his sword, lifts the trough or lies down.

In his mother's house stands a chest. **X** opens a page with what lies in it and what he could put in. Some of the things in it are hers and stay hers, also when he takes them out. A quilted aketon, a mail shirt and a helmet with a collar of mail belong to the lord. They go on over the shirt one by one, stop cuts, and weigh 16 kg, which he feels when he runs and strikes. Every morning a loaf and a cup of ale out of her own stock lie on the table, unless those of the day before are still there. So he never has to go hungry for want of money.

**X** near somebody who sells, at his work or awake at home, opens a page with what he has, what he would take, and the work there is with him. The price stands beside each thing in coins and as a sum, and the lines on the right say why it is higher or lower than usual or why he refuses. It is one price for everybody: it follows from the kind of the thing, its state and the season, and he asks an eighth less of somebody who has worked for him in the last four weeks. As long as the page is open, a deal can be undone for the same money. The smith buys arms and tools, mends them by the hour and pays for a day at the bellows once a week. Alan has ale, bread and cheese of Joan Brewster with him and takes old clothes for her. Richard Dobson, the grave, sells the forfeited sword out of the court's chest from 18 September on, at home only. John Carter brings a long sword home from the market at Malton and sells it from 13 September on, for 3s 6d and against ready money. From the first day on he also sells a brown mare with saddle and bridle for 13s 4d. Whoever stands in the stock file and in the cast trades without another line of code.

Whoever has no money can sometimes pay later. The smith waits only for a man who has worked for him in the last four weeks, and for 18 pence at the most. Joan Brewster cuts 4 pence on a stick for anybody. The page says for how long: until the next feast on which people settle, at least two weeks away. The sixth leaf behind **I** and the fourth one of a page of trade show what he owes and until when, with the rent that his mother owes for two years. He pays a debt where he made it, all of it or as much as he has. A wage or the price of something he sells goes against it first. When a day has passed unpaid, nobody else gives him time. The court does not ask about it yet.

The trough of dough brings a farthing when it stands at the common oven, once a day, and in September the reapers' bread and ale bring the rest of twopence. Nobody works on Sundays and feasts, though the smith still buys and sells. What people have at home is in [`assets/life/stock.json`](../assets/life/stock.json). It goes down when they sell and comes back on a day, and whoever has no money left cannot buy anything.

Hazel grows from old stools behind his mother's house and along its fence. With the hatchet that lies on her chopping block, **X** takes him to one of them, and he cuts for as long as the left button of the mouse is down. The rods fall beside him. When all twelve are off, **X** binds them into a faggot, takes that on his left shoulder and sets it down again. Under it he walks slowly, and it falls when he has to fight. Alan buys it for Joan Brewster until she has six, and she burns them when she brews. What he does himself he gets better at, and the last leaf behind **I** shows his skills. The [page on wood](history/wood.md) says what is known and what is ours.

The pond south of the church has a low bank in the west, where he can wade in. He gets slower the deeper it is, and from the chest on he swims: **W** swims where the mouse points, **S** keeps him up where he is, and **Shift** swims harder and tires him soon. On his feet with his head out he gets his breath back. His clothes stay wet for some hours and dry sooner by a hearth, the water puts out his light and spoils his bread, and with both hands full or a sword drawn he goes no deeper than his waist. Mail pulls him under, and he has to walk out before his air is gone. The [page on swimming](history/swimming.md) says what is known and what is ours.

He can also take up a trade. The fifth leaf behind **I** names two of them. **X** asks the master for it when he is near, and **X** once more takes service with him. Then he comes on every day of work, does a part of it with his own hands and is paid at the end.

- **Smith's man** with Nicholas Smyth, from seven in the morning, 2d a day and food. He brings two baskets of charcoal, blows until the iron is yellow and strikes with the long hammer where the smith points, for two horseshoes. The left button does the work and **W** lets go.
- **Watchman** with Henry Rogerson, the constable, from eight in the evening at the south end of the lane, 1d a night and bread. He takes a lantern and a staff, walks to the north end and back twice, tries the doors and sends home whoever is out without a light. There is a watch until Michaelmas, and again from Ascension Day on.

After three days and after ten he gets more. If he stays away for three days, the master takes somebody else and does not want him back for a week. The [page on trades](history/trades.md) says what is known of such service and what is ours.

What belongs to somebody can be taken with **X** all the same, such as the whetstone on the sill behind the smith. Whoever sees it says so, and the owner comes and wants it back. **X** gives it back, and that is the end of it. **N** says no, and then he goes to the constable, who asks once more and takes the player along after another no. A sword drawn where people live makes them cry out. The men who hear it come and stand round him until he puts it away. The second time, or after a while, he has to give it up. He can ask the constable for it, who gives it back once somebody answers for him for whom he has worked. Nobody knows of anything that he has not seen or heard himself or been told, and nothing on the screen says what others know. As long as the constable is not in the cast, another man speaks for him.

The law grows harder each time. Whoever goes with the officer is led away before everybody's eyes: the officer steps behind him, ties his hands on his back and walks him off. The block for beheadings stands in its place all year round, in the village as in York. The first theft or drawn blade costs him a night, or a few hours if somebody answers for him. For the second one, or for the first wound, he stands in the pillory on the green on the next working morning at nine and gets eight strokes on his bare back. **X** shuts his eyes, and it is noon. Then they let him go, and **X** puts his clothes on again. After that the next theft or wound costs him his head, and so does a killing at any time. **X** lays it on the block. The [page on punishments](history/punishments.md) says what of this is known and what is ours.

Whoever is killed stays dead. If William loses his head, **R** goes back to the last morning on which it was not yet too late for him. If he is only struck down, **R** lets him wake up at home.

### York

The whole city within its walls. It is made once from a prepared village, which takes about five minutes on a quiet computer, up to 7 GB of memory and Python with NumPy, SciPy and Pillow.

~~~powershell
python tools/city/whole.py out/york out/holding/village
.\out\EnglandRPG.exe --york --live out/people/york.json
~~~

The cast is a file as above, with two men at least and without `yard` and `beasts`. The second stands in the gate and needs a full body. The others are people from `assets/life/york-people.json`, for whom a light body is enough. `tools/city/crowd.py` makes that list and their days, and has to run again when the places of York have changed. `tools/city/build.py` in the place of `whole.py` makes only the first quarter, from the road outside Monk Bar to the Thursday Market, in about a minute. It writes its own places over those of the whole city in `assets/life/york-places.json`, so after it `crowd.py` has to run and the game has to be built again.

One can walk and ride there from the village. The [way](engineering/way.md) between them is a place of its own, 1.5 km long, and made once as well:

~~~powershell
python tools/way/make.py out/way out/holding/village
~~~

Then `"land": ["../way/lane-a.json"]` goes into the cast of the village, and these two places at the end of the line that starts it:

~~~powershell
--place way out/way/way.json out/people/way.json --place york out/york/york.json out/people/york.json
~~~

The road leaves the village in the north-west, past the North Manor. While he is on it the next place is loaded, and nothing stops him in between. Without the way, `--place york` alone still leads there by a dark picture, and that takes him [seven hours or five](history/road.md). In York he walks, fights, waits, eats and changes his clothes as in the village, and buys at the open shops. The [page on York](history/york.md) says what is known of these streets and what is ours, and [another](engineering/york.md) how they are made.

From a gate of York a carrier takes him to [Castle Urquhart](history/highlands.md) on Loch Ness and back, [on a cart, on a pony and in a boat](history/highland-road.md). That wants four more places, [made once](engineering/highlands.md#make-them-again):

~~~powershell
--place galtres out/highlands/legs/galtres/galtres.json out/people/galtres.json --place border out/highlands/legs/border/border.json out/people/border.json --place drumochter out/highlands/legs/drumochter/drumochter.json out/people/drumochter.json --place urquhart out/highlands/urquhart/urquhart.json out/people/urquhart.json --winter urquhart out/highlands/winter/urquhart.json
~~~

Simon Tait, the carrier, belongs into the cast of York, Bethoc and her ponies into that of Drumochter, and the twenty people of `assets/life/highlands-people.json` into that of Urquhart. `--winter` names the scene that a place has from November to March, and is not needed.

Whoever has [the one road](engineering/one-road.md) can also go there himself, on foot or on a horse, out of York by Bootham. That wants six places more, and the lane before York in the cast of the city, as `"land": ["out/highlands/road/york/lane-n.json"]`:

~~~powershell
--place vale out/highlands/road/vale/vale.json out/people/vale.json --place wear out/highlands/road/wear/wear.json out/people/wear.json --place tweed out/highlands/road/tweed/tweed.json out/people/tweed.json --place tay out/highlands/road/tay/tay.json out/people/tay.json --place mounth out/highlands/road/mounth/mounth.json out/people/mounth.json --place ness out/highlands/road/ness/ness.json out/people/ness.json
~~~

The people of the road are in `assets/life/road-people.json`. A bed stands in the house by the stone cross, by the ferry over the Tweed, in the yard by the Tay and in the hut on the pass.

### Graphics

To match the [screenshots](images/README.md#camera-settings), start with **Esc → Options**.

1. Choose **Borderless fullscreen** and a **Resolution** that matches your monitor’s aspect ratio. The game fits the image to the desktop without stretching. A 16∶10 image on a 16∶9 screen leaves bars at the sides.
2. Open **Graphics**. On the **NVIDIA DLSS** page, set **Image quality** to **Quality** and **DLSS model** to **Preset M**. Leave **Ray Reconstruction** and **Neural Rendering** off. The model setting requests a preset from the driver.
3. Choose **Apply**. If the display size or mode changes, select **Keep settings** within 15 seconds or the previous settings return.

| Options | Graphics |
|:---:|:---:|
| [![Village display, resolution, graphics, audio and mouse options at 1440p](images/options.webp)](images/options.webp) | [![NVIDIA DLSS page showing Quality, Preset M and the 1440p render and output sizes](images/graphics.webp)](images/graphics.webp) |

The **Render** size is the path tracer’s input to DLSS. **Output** is the reconstructed image. These commands select DLSS 4.5 Quality for one run from the repository root.

| Screen | Render | Output | PowerShell command |
|---|---:|---:|---|
| 16∶9 | 1707 × 960 | 2560 × 1440 | `.\Village.cmd --fullscreen --width 2560 --height 1440 --dlss quality --dlss-model m` |
| 16∶10 | 1707 × 1067 | 2560 × 1600 | `.\Village.cmd --fullscreen --width 2560 --height 1600 --dlss quality --dlss-model m` |

A start overrules only what its command line names. Everything else comes from the settings you saved, and without `--width` and `--height` the saved display is restored as well. **Apply** saves preferences in `%LOCALAPPDATA%\EnglandRPG\settings.json`. Other image quality choices include Balanced, Performance, Ultra Performance and DLAA.

### Reflex and Frame Generation

On supported hardware, a new interactive session starts with **NVIDIA Reflex** on, **Frame Generation** at the highest supported fixed multiplier up to **6×**, and **Vertical sync** off. Change these in **Esc → Options → Graphics** and choose **Apply**. Saved choices, including Off, take precedence on later launches. The engine ignores the disabled placeholders in profiles from builds that lacked these controls.

Frame Generation requires Reflex, a compatible NVIDIA GPU and driver, and [Windows hardware-accelerated GPU scheduling](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_G.md#10-requirements). The viewer never changes this Windows setting. You can select **On + Boost** or turn generation off and use vertical sync. [NVIDIA's Vulkan support](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_G.md) limits these controls to fixed multipliers with vertical sync off during generation. The viewer pauses interpolation on menu pages and debug views. Names, hints and speech over the running game do not pause it: the viewer hands Streamline the scene without the text and how much of each pixel the text covers, so that only the scene is interpolated. An unfocused window can present only rendered frames even when generation is selected.

Use `--reflex off|on|boost`, `--frame-generation off|2x|3x|4x|5x|6x` and `--vsync off|on` for one run. For a short focused check, run `.\Village.cmd --fullscreen --dlss quality --dlss-nr off --check-generation 144`. The window closes automatically and reports rendered FPS and Streamline presents per second separately. The latter includes generated frames and does not measure monitor scanout or simulation speed. Keep the game in focus during this check.

For an existing Village build, extract the [tested SDK](https://github.com/NVIDIA-RTX/Streamline/releases/tag/v2.14.16) so `out\sdk\streamline-2.14.16\include\sl.h` exists. Close the game and run `.\tools\prepare.ps1 -BuildSet Engine`. This keeps the installed Super Resolution runtime. The build can use Streamline’s bundled NGX headers and library. An explicit `-StreamlineSdk` path takes precedence over `STREAMLINE_SDK` and the local folder. Pass `-StreamlineSdk ''` with a standalone DLSS SDK to omit presentation support.

Keep the prepared `streamline` and `fg-sync` folders alongside the executable. With Streamline 2.14.16 and DLSS-G 310.9.16, the viewer uses an application-local Vulkan layer to synchronize the SDK's transfers, latency markers and presentation semaphores. It requires Vulkan present fences and installs nothing system-wide. Without the optional runtime, normal rendering still works. Offline renders and hidden timing tests keep generation off by default.

### Neural Rendering

This optional experiment runs on the tone-mapped frame before the overlay. The menu reports detection separately from activation. The renderer checks the NVIDIA signature and requires the requested library to load. It looks for `dlss\nvngx_dlssnr.dll` beside the program first and then for `C:\DLSS5infy\build\bin\Release\nvngx_dlssnr.dll`. Set `ENGLANDRPG_DLSSNR` to the full DLL path to override it. This is an experimental use of NGX feature 18 and requires a compatible runtime and driver. No NVIDIA binaries are included. Whoever has never changed the setting gets **Automatic**: the filter is on wherever the runtime is found.

```powershell
.\Village.cmd --fullscreen --width 2560 --height 1440 --dlss-nr on --nr-style 0 --nr-intensity 50
```

Go to **Graphics → Neural Rendering → Advanced → Processing order** to change when the model runs. Select **Before upscale** (`--nr-stage before`) to process the smaller input to DLSS Super Resolution. At 2560 × 1440 with Quality selected, this processes 1707 × 960 pixels. The engine uses the jittered material sample for each input pixel, restores scene-linear colour for DLSS and applies rain and the interface at display resolution. Fine features such as hair can look softer. **After upscale** (`--nr-stage after`) processes the full display image and remains the default. Ray Reconstruction always runs first so it can use the original radiance and guides. The startup log prints the effective order and dimensions.

Use `--nr-style 0|1|2`, `--nr-intensity`, `--nr-tone`, `--nr-structure` and `--nr-skin` (integer percentages), `--nr-auto-mask on|off` and `--nr-mask full|surfaces|opaque`. The optional `--nr-preset auto|a|b|c|d|e|f|g` requests a preset at creation. The presence of a key or successful creation does not establish that the DLL contains different weights for each hint. Offline transport references bypass all NVIDIA image transforms.

[Bank.cmd](../Bank.cmd) opens the prepared Village on foot at the pond in 2560 × 1440 borderless fullscreen. It requests DLSS Quality and the Natural Neural Rendering profile. Prepare the Village again after changing the Blender assets. The bank test needs the optional runtime above. [Village.cmd](../Village.cmd) remains the normal entry point.

Go to **Esc → Options → Graphics → Neural Rendering → Surface layers**. Choose a material to adjust its intensity, tone, structure, colour and sample count. Use Apply to keep the changes. The engine derives the layers from surface hits, including the grass fraction on blended ground. The renderer allocates the light paths. The experimental runtime receives colour and a control mask. The model evens out light and leaves the shadow of a man on a sunlit lane much too weak, even with tone at 0. So the engine puts its own light back afterwards, as far as the tone of the material does not allow a change: 0 keeps all of it, 100 leaves the light to the model.

```powershell
.\Bank.cmd --nr-layer grass=95,15,100,2 --nr-colour grass=0,10,20,15
.\Bank.cmd --nr-view layers
```

`--nr-layer` takes intensity, tone and structure percentages followed by paths per camera hit. Use 0 for automatic, 1, 2 or 4. Water always follows at least two directions. `--nr-colour` takes signed lightness, warmth, saturation and optional contrast. `--nr-soft-colour on` blends these colours over a few pixels, so that thin twigs before a bright sky do not turn into beads when wood and sky are set very differently. `--nr-view` accepts `beauty`, `layers`, `samples`, `intensity`, `tone`, `structure` or `depth`. The depth view is black at a quarter of a metre, every doubling is as much lighter as the last up to four kilometres, and the sky is white. [Two tools](../tools/photo/README.md) use it and the layers to compare a picture with a photograph. For bounded replay reports, `--record surfaces` summarizes visible parts and materials without writing a sequence of images.

### Speed figures

[tools/bench.py](../tools/bench.py) measures the walk and the fight at 2560 × 1440 on a repeatable script and splits the time by graphics pass and CPU section. See the [method and its options](engineering/motion/performance-method.md#live-walk-and-fight). Add `--regroup off` to any launch to trace without [regrouping paths by surface](engineering/motion/regrouping.md), for a comparison or if a driver has trouble with it. `--join off` gives every fixed mesh of the village [a ray structure of its own](engineering/acceleration.md#stable-hit-identity) again. The picture stays the same and tracing takes longer.

~~~powershell
python tools/bench.py out/bench/plain out/EnglandRPG.exe
~~~

### Controls

| Control | Action |
|---|---|
| Left click, Tab | Click to look around. Tab releases or recaptures the mouse. |
| WASD, Shift | Walk or hold Shift to run. Carrying the trough limits movement to walking speed. |
| Arrows, wheel | Turn the view and adjust the field of view. |
| Q, E | Fly down or up. Use Scene controls to return to walking. |
| X | Look at a gate peg to swing or stop the leaf. At the board, lift or replace the trough. Set the trough down at the oven board. |
| Esc → Viewpoints | Visit West Row, the cart, the bread board, the oven, the churchyard, the nave, the pond, the garden, the north and east houses, the North Manor barn or the gate. |
| Esc → Scene controls | Choose weather, hold motion or wind, switch the lighting, choose walking or free flight, start the guided walk or return to the start. Open both gate leaves for the walk. |

### Weather

Open **Esc → Scene controls → Weather**. Selecting a condition resumes the walk. **Passing shower** runs a three-minute cycle from cloud build-up through heavy rain and a drying interval. **After rain** holds the wet ground and brighter sky. Hold world motion to freeze weather. Switching wind off keeps the rain falling vertically.

[Rain.cmd](../Rain.cmd) launches the prepared Village in steady rain. The regular launcher still starts fair. For repeatable captures use `--weather fair|overcast|drizzle|rain|downpour|clearing|shower`. A recorded step can override that choice with its own `weather` field. In a route, `time.wind` supplies the clock in seconds. See [rain, shelter and wet ground](engineering/holding/weather.md) for the render path and checks.

[Recorded village walks](engineering/holding/walk-review.md) use fixed camera and input paths. Start `.\Village.cmd --experiment` to add the camera shake test to Scene controls.

### Audio

[Rain.cmd](../Rain.cmd) starts the Village in steady rain. Walk from the ruts onto grass, through the open cottage doorway, or across the nave. Try **After rain** to hear your feet on wet ground without the falling rain. In flight the listener still hears the rain, with footsteps silent.

Open **Esc → Options → Audio** to adjust **Master volume**, **Rain** and **Footsteps**. The Audio page previews your edits. While walking, **Test footstep** samples the surface beneath you. Use **Restore defaults** to return all three levels to 100% and **Apply** to save. The other pause pages and loss of focus silence playback.

Use `.\Rain.cmd --mute` for a silent session. The game also continues silently if it cannot open the default audio output at startup. The [listening route](engineering/holding/sound.md) records 48 kHz stereo WAV from the same mixer without opening a device.

### Start menu

`EnglandRPG.exe` opened without arguments shows a start menu if a file `play.json` lies beside it: Continue, New Game, Load Game, Settings and Quit. The menu is painted without the graphics card and is there at once, on a leaf like those of the book. The village then loads in the same window, and sheets with maps, things of the time and the keys follow each other meanwhile ([what they say](history/loading.md)). **Esc → Main menu** saves the village and goes back. The settings are the ones of the pause menu, and **Settings → Dev → Demo scenes** starts the scenes that `play.json` lists.

**New Game** shows [where the story can begin](story/beginnings.md) if `play.json` names more than one beginning: the places stand beside each other as pictures, with the person whom one plays there and one line. The mouse, the arrows or the stick go from one to the other, and a click, **Enter** or **A** begins. Each beginning has the id that it has in `assets/story/beginnings.json`, a picture, how far to the right in it its person stands, and a command line of its own if it does not begin in the village:

~~~json
"begins": [
  { "id": "wharram", "picture": "begin/wharram.png", "middle": 0.4 },
  { "id": "york", "picture": "begin/york.png", "middle": 0.6 }
]
~~~

Without them a new game begins in the village, on the evening on which William comes home.

New games are saved as `saves/001.json` and so on beside the settings and never replace another one. The older `parish.json` stays where it is and is in the list too. The window is maximised at first and later opens as it was left, which `window.json` keeps.

```json
{
  "folder": "game",
  "env": { "ENGLANDRPG_DLSS_DIR": "..." },
  "village": ["village.json", "--view", "--live", "cast.json"],
  "demos": [{ "name": "Village in the rain", "about": "In a downpour", "args": ["village.json", "--view", "--weather", "downpour"] }]
}
```

`folder` is where the game runs, counted from `play.json`, `env` holds variables that are set for it, and `village` and the `args` of the demos are ordinary command lines. Without `play.json` the program starts the prepared village as before.

## Lighting studio

The studio uses the same renderer as the village. The stone inside the hearth sees the flames directly. The plaster behind the hood only receives firelight after a bounce. Try the two light switches separately, then move the vessel across the light and shake the camera.

| Key | Experiment |
|---|---|
| F6 | Shake the current view, apply a sharp jolt and recover. |
| M | Start the vessel moving back and forth or return it to its mark. |
| U, I, N | Switch the key, fill or fire independently. |
| O | Cut or restore all power in one frame. |
| J, K | Move the key or shutter between endpoints, even while paused. |
| L, G | Start or stop continuous motion of the key or shutter. |
| Space, R | Pause the experiment, including the flame and camera shake, or reset it. |
| [ and ] | Adjust exposure. Raise it to examine firelight alone. |

The [studio test guide](engineering/studio.md) covers reproducible shake, lighting and motion experiments, source isolation and high-sample reference comparisons.

## Guided walk and studies

Prepare the `Studies` set first. The test [jug](history/jug.md), [shuttered opening](engineering/grain/README.md) and [diffuse room](engineering/room/README.md) each have separate checks. See the [Cycles scene](../fixtures/room/room.blend) and [linear comparison](engineering/room/comparison.json) for the room test.

[Walk.cmd](../Walk.cmd) opens a [twelve-second route](engineering/motion/walk.md) past a moving shutter, a working board and the elder outside the opening. The light behind the elder is a finite test panel. Its moving leaves affect shadows even after leaving the frame.

[![Sunlit opening with the elder outside](engineering/motion/walk-16.png)](engineering/motion/walk-16.png)

[Working board at five seconds](engineering/motion/walk-302.png) · [Shutter at nine seconds](engineering/motion/walk-533.png) · [Shutter and wind tests](engineering/motion/README.md) · [Off-camera shadows](engineering/combined/README.md)

| Key | Action |
|---|---|
| WASD, Shift, click, Tab, wheel | Walk, run, capture or release the cursor and adjust the lens. |
| Q, E, C | Fly down or up and switch between free inspection and walking. |
| P, R, Space | Follow or leave the guided route, reset the view or hold the scene. |
| L, G, B, O | Hold or resume the panel, shutter and wind independently, or toggle power. |
| J, K | Move the panel or shutter immediately. Resume continuous travel with L or G. |
| F, T, V | Compare reconstruction and raw or spatial lighting, inspect history and motion, or isolate lighting components. |
| [ and ], H | Adjust exposure or switch the highlight curve. |
| F11, Esc | F11 toggles fullscreen. Esc opens the pause menu. |

[Inspect.cmd](../Inspect.cmd) also opens individual studies. Choose **2** for the [elder](engineering/elder/README.md), **3** for the [jug](engineering/jug/README.md), **4** for the shutter, **5** for an off-camera reflection, **6** for glass and **7** for a diffuse room. **8** removes the tree from the opening. **0** restores the earlier [fruit placement](engineering/grain/seating.md). See the [glass comparisons](engineering/optics/walk/README.md) and [foliage tests](engineering/foliage/README.md) for the measured limitations.
