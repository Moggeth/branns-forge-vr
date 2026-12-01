# Smithy oak

Run `python build_oak.py` with NumPy and Pillow to regenerate the colour, normal and roughness maps in `logs/smithy-oak/`. The script also renders a test beam and reports wrap-edge and interior pixel differences. The original textures use deterministic periodic noise and a fixed seed. They contain no third-party scans.

Grain runs along V. The 1024-square colour map is sRGB, the tangent normal uses OpenGL +Y and roughness uses the red channel. Two broad tones carry the grain at a distance. Pores, ray flecks, shallow adze marks and two healed knots form the finer relief. Raised fibres are slightly lighter and smoother than the hollows. The median finish is matte, with the middle 90% of roughness values between 0.63 and 0.80.

Review the preview, then copy the three PNGs to `godot/assets/smithy/smithy/`. Keep the mipmapped texture imports. The [architectural UV finishing pass](../smithy/align_timber.py) orients the map along individual members in the two hall models.
