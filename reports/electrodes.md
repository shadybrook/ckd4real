# Virtual electrode configuration

Numbers below are the fields in `configs/electrodes.yaml`. A null field is a number the cited source does not state. Copied motor-cortex devices are recording descriptions: `can_stimulate` is false. The hippocampal array is a model, placed on a curve rather than copied onto motor cortex.

Stimulation amplitudes elsewhere in this repository are model currents. They are not clinical charge or pulse-width settings.

## Neuralink research threads, 2019

Source: Musk and Neuralink, J Med Internet Res 2019;21(10):e16194. doi:10.2196/16194.

- Up to 96 threads, 32 electrodes each, 3,072 electrodes. Arrays with 48 or 96 threads were also fabricated.
- Linear-edge spacing 50 µm. Tree spacing 75 µm.
- Thread width 5 to 50 µm, thickness 4 to 6 µm.
- Typical thread length about 20 mm. That is the fabricated length, not insertion depth. Insertion depth is null.
- In the surgeries in that paper, threads were more than 300 µm apart, in a 4 by 7 mm craniotomy.
- Stimulation is not specified. `can_stimulate` is false.

## Neuralink N1

Source: Neuralink PRIME Study brochure, and the PRIME Study Progress Update of 12 April 2024.

- 1,024 electrodes distributed across 64 threads.
- 16 electrodes per thread is 1024/64. The brochure states the two totals and does not state 16. The field is marked inferred.
- Spacing, thread length, and insertion depth are null.
- The cited descriptions are a recording implant. `can_stimulate` is false.

## Utah array in BrainGate, Hochberg 2006

Source: Hochberg et al., Nature 2006;442:164-171. doi:10.1038/nature04970.

- 100 electrodes on the array, 96 available for recording, 10 by 10 grid.
- Electrodes protrude 1 mm from a 4 by 4 mm platform.
- Figure 1 caption gives the pitch as 400 micrometres. PDF text extraction renders the micrometre glyph as mm ("spaced 400 mm apart"). 400 mm does not fit the 4 by 4 mm platform, so the config records 400 µm.
- Impedance at manufacture 322 ± 138 kOhm.
- The paper uses the array for recording. `can_stimulate` is false.

## Utah intracortical electrode array, Maynard 1997

Source: Maynard, Nordhausen, and Normann, Electroencephalography and Clinical Neurophysiology 1997;102:228-239. doi:10.1016/S0013-4694(96)95176-0.

- 100 needles, 10 by 10, on a substrate 4.2 mm on a side and 0.2 mm thick.
- Needle length 1.2 mm. This is not the 1 mm length in Hochberg 2006. Both numbers are kept, on the device each paper describes.
- Center-to-center spacing is not stated in the text used here, so it is null. It is not filled in from Hochberg 2006 or from the 1990 fabrication paper.
- Exposed tip about 50 µm in those experiments. Impedance 80 to 150 kOhm.
- `can_stimulate` is false.

## Hypothetical hippocampal array

Not an existing device. Counts follow the N1 totals (64 threads, 16 contacts, the 16 marked inferred). Spacing along a thread uses the 2019 linear-edge 50 µm value because N1 spacing is unstated. Separation between threads uses the 2019 lower bound of 300 µm as a modeling choice. Threads lie on a cylindrical arc of radius 8 mm, which is also a modeling choice. Insertion depth is null.

Recording radius is 80 µm and each neuron is anchored near a random contact with 30 µm of scatter, so most contacts see no cell. Every fourth contact is stim-capable inside the model only. Half of the spikes at a contact are dropped, and count noise with standard deviation 0.15 is added. Those losses are model choices, not a measured yield from either company.
