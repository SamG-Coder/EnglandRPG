# Pores that stay on the skin

The temporal filter resamples its history by a fraction of a pixel on every jittered frame. In a portrait a pore is one to three pixels wide. A few such steps blur it, and the spatial filter removes the rest. Skin then looks like wax however good its material is.

## Keep the detail out of the filters

[trace.comp](../../../shaders/trace.comp) finds the pores at the primary hit. It writes three ratios for that pixel into the spare channel of the glossy record, packed by [skin_guide.glsl](../../../shaders/skin_guide.glsl).

| Ratio | Bits | Meaning |
|---|---|---|
| `sun` | 12 | Reflected sunlight per unit of diffuse sunlight |
| `relief` | 8 | Diffuse sunlight on the pore wall over that on smooth skin |
| `sheen` | 9 | Reflected surroundings over those on the smooth surface |

[reproject.comp](../../../shaders/reproject.comp) takes the sun out of the measured reflection and divides the rest by `sheen`. Both come from the same light samples, so a shadow cancels exactly. What remains varies slowly over the face, and the filters can average it without harm. After the last level [atrous.comp](../../../shaders/atrous.comp) gives each pixel its own three ratios back.

The eyes write the same record. Tears fill the corner between the lower lid and the globe in a hollow arc four tenths of a millimetre high, and the line of light in it is one to three pixels wide. The wet white beside it counts as a mirror. The spatial filter averages the reflection of a mirror over its whole lobe, so the line used to vanish completely.

Tears reflect a few hundredths of the light. A path that follows the reflection only that often meets the bright sky so rarely that the temporal pass takes each hit for an outlier and cuts it. The wet parts of an eye therefore trace the reflection for one path in ten. The body colour is scaled up by the same share, so the picture keeps its energy.

Outdoors `sheen` compares the sky and the ground that a pore wall and the smooth skin mirror. In a room it counts both lamps with their size and direction. The main lamp alone is not enough. The side of the face turned to the second lamp then kept no pores in its sheen and showed a hard edge along the triangles where the main lamp sets.

The diffusion through skin runs between the two, in millimetres and for each colour. [skin.glsl](../../../shaders/skin.glsl) applies `relief` after it, strongest in blue and weakest in red, because red light travels too far to show a pore wall.

## Filter the relief by the pixel

[skin_surface.glsl](../../../shaders/skin_surface.glsl) defines pores, furrows, small plates and three octaves of uneven ground in millimetres on the chart of the body. Each profile is a Gaussian or a smooth wave. Its convolution with the projected pixel has a closed form, so the shader never samples finer than the pixel.

The spacing of the plates is one constant for each part of the body. A spacing that varies across the face multiplies its own gradient by the distance from the origin of the chart, and that shears the net into long streaks beside the eyes.

The slopes that a pixel cannot show widen the reflection instead. The sum of both should stay the same at any distance, or a highlight changes its breadth as the camera moves away.

Mean square slope on a cheek, times 1000, from a direct sum over the same functions:

| Footprint, standard deviation in mm | Shown | Kept in the reflection | Sum |
|---:|---:|---:|---:|
| 0.00 | 28.2 | 0.0 | 28.2 |
| 0.05 | 20.5 | 5.8 | 26.3 |
| 0.12 | 10.7 | 14.6 | 25.4 |
| 0.25 | 4.6 | 20.6 | 25.3 |
| 0.80 | 0.9 | 24.2 | 25.1 |

## Replay

[steady.py](../../../tools/people/steady.py) films a turn round the head at 0.35 degrees a frame, about four pixels, and stops. The last moving frame and the picture after it has settled show the same pose, so any difference is the filter's.

~~~powershell
python tools/people/steady.py target/release/EnglandRPG.exe RESIDENT/resident.json out/steady
~~~

| Film | Detail displaced | Same pattern | Strength of the detail | Pixels that flash |
|---|---:|---:|---:|---:|
| First man, eyes, between two lamps | 0.03 px | 0.98 | 1.01 | 0.001 % |
| First man, face, sun, earlier state | 0.04 px | 0.98 | 0.98 | 0.06 % |
| Second man, eyes, sun, earlier state | 0.03 px | 0.99 | 1.00 | 0.17 % |

**Detail displaced** is the shift between the two frames in display pixels, the median over all patches of bare skin. **Same pattern** is their correlation at the best shift, **strength** the contrast left while moving. A pixel **flashes** when it differs from both neighbouring frames by more than 14 of 255 in the same direction.

Only the first film shows the shaders as they are now. The two in the sun were made before the last changes to the iris and the paint. There is no film in rain yet, and none of the engine before this work.

## Light on the iris

The iris lies behind a clear shell, and a shadow ray stops there. Its light then comes only from scattered rays that leave between the lids and happen to meet the sky, the sun or a lamp. For a lamp of the showroom that is one ray in eighty. The temporal pass takes such a hit for an outlier and cuts it, and the brightness test of the spatial filter loses more. Against a converged picture the iris kept three quarters of its light under cloud and two fifths between the two lamps of the showroom.

[eye.glsl](../../../shaders/eye.glsl) solves the refracted path from the iris to the sun and to both lamps instead. [trace.comp](../../../shaders/trace.comp) leaves those hits out of the part that goes through the filters, and the raw film keeps them. Only the sky is still left to chance. On an iris it passes the outlier test, and neighbours are weighed by their shape alone. The lit part of the iris now agrees with the converged pictures within five per cent under cloud and between the lamps. Its rim stays up to a quarter darker between the lamps.

## The sun in an eye

The front of the eye is a mirror of two per cent with a radius of seven to nine millimetres. Its image of the sun is a twentieth of a millimetre wide, far below a pixel. A ray through the pixel met it in about one frame of a hundred, and that frame flashed. [eye.glsl](../../../shaders/eye.glsl) now spreads the same energy over the pixel and sends one ray from the mirror point to see whether a lid or a lash is in the way.

## Drops of rain

Rain stands on skin in small drops. A drop gathers light over its whole dome, so the skin seen through it is paler than the skin beside it. Only the edge that leans to the ground is darker. With a dark upper rim every drop looks like a dent.

The shading follows drops with a contact angle of 45 degrees under a rain sky, traced with refraction, inner reflections and diffuse return from the skin. Brightness of the skin seen through a drop, where 1 is the skin beside it:

| Skin faces | Middle | Loss at the rim | Further loss at the lower edge |
|---|---:|---:|---:|
| Ahead | 1.52 | 0.68 | 0.31 |
| 30 degrees upwards | 1.42 | 0.54 | 0.23 |
| 60 degrees upwards | 1.37 | 0.47 | 0.12 |
| The sky | 1.36 | 0.46 | 0.00 |

The first loss grows with the square of the distance from the middle, the second with its cube. The shader stays within about a tenth of the traced drops. Red light spreads below the skin and evens out half of the difference, green and blue light keep most of it. Drops do not run or join.

## Limits

- The three ratios use the smooth normal as their reference and a rough model of the surroundings. Strong local colour in a reflection is averaged with its neighbours.
- The chart of the body is drawn out of shape at a few places. Pores are 1.5 to 1.9 times as long as wide on the temples. The most distorted fiftieth of the face reaches 2.7 and that of the nose 3.8.
- Older fittings carry no rest position on skin outside the charts. They get pores on the charts only.
- The GPU time is not measured in a quiet run yet. One run beside other work, with nobody in view, took 0.4 to 1.6 ms more for each frame than before.
