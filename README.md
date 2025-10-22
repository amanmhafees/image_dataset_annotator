# Image Annotator

A small interactive image annotation tool for drawing bounding boxes on images, choosing box color, and saving annotations. The class label for each image is taken from the image's parent folder name.

## Features
- Click-and-drag to draw bounding boxes.
- Choose box color via RGB sliders or a color picker.
- Buttons: Save & Next, Skip, Reset Boxes, Quit.
- Saved image is overwritten with drawn boxes and label text.
- Annotation file (.txt) created next to each image (one line per box).

## Annotation format
Each annotation file uses the same basename as the image and a `.txt` extension. Each line:
<label> x_min y_min x_max y_max

Coordinates are in pixels relative to the original image. Example:
STOP 34 12 128 150

## Requirements
- Python 3.7+
- Pillow (`pip install pillow`)
- Tkinter (usually included with Python; install platform-specific tk packages if missing)

## Run
From the project directory:
python annotator.py --dataset "D:\Main Project\Annotate\dataset"

If `--dataset` is omitted, the default `d:\Main Project\Annotate\dataset` is used.

## Notes
- The tool overwrites original images when you click "Save & Next". Back up your dataset if you need to keep originals.
- Labels are derived from the parent folder name of each image — organize images into folders named by class if desired.
- Images are displayed scaled to fit the window; saved annotations use original image coordinates.

## Recommended workflow
1. (Optional) Organize images into class-named folders.
2. Run the annotator and draw boxes for each object.
3. Click "Save & Next" to write the annotated image and `.txt` file.

## License
Use as you like. No warranty.
