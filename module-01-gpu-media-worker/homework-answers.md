# Homework 1 answers

1. I created a set of storybook scenes about a small blue cloud finding its way home. I chose it because it gives me one clear character to follow across ten scenes, making visual consistency easy to judge.
2. Sana (`Efficient-Large-Model/Sana_1600M_1024px_diffusers`).
3. Image.
4. Nebius Serverless AI Endpoint, called from the lesson notebook on my laptop.
5. NVIDIA L40S Intel, preemptible.
6. 2.5737 seconds median per image (about 2.57 seconds).
7. About $0.00050 per image at N = 1,000, GPU-only, using the displayed $0.65/GPU-hour rate and the lesson 05 formula: fixed run cost / N + median generation cost per image.

The startup time was 144.407 seconds and model load was 48.842 seconds, measured from Endpoint logs. The ten client-side image requests took 26.0324 seconds total. These prices are list-price estimates; usage had not posted when checked.
