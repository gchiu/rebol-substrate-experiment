Red [
	Title: "Reference: the calls of RedCV's imagecontour.red, without its window"
	Note:  "Compile with -r; libraries from https://github.com/ldci/redCV in %redcv/"
]
#include %redcv/libs/core/rcvCore.red
#include %redcv/libs/matrix/rcvMatrix.red
#include %redcv/libs/imgproc/rcvFreeman.red
#include %redcv/libs/math/rcvStats.red

args: split trim/with any [system/script/args ""] #"'" " "
mode: args/2
reps: to-integer args/3
fg: to-integer args/4
img1: load to-file args/1
size: img1/size
ms: func [t] [round/to (to-float difference now/precise t) * 1000.0 0.01]
timed: func [name body /local t] [
	t: now/time/precise
	loop reps [do body]
	print ["TIME" name round/to (to-float now/time/precise - t) * 1000.0 / reps 0.001]
]
img2: rcvCreateImage size
mat: matrix/init/value 2 32 size 0
timed "convert" [either mode = "WB" [rcv2WB img1 img2] [rcv2BW img1 img2]]
timed "image2mat" [rcvImage2Mat img2 mat]
timed "count" [surface: rcvCountNonZero mat]
if fg = 0 [surface: size/x * size/y - surface]
timed "binary" [bmat: rcvMakeBinaryMat mat]
timed "left"  [l: rcvMatleftPixel bmat fg]
timed "right" [r: rcvMatRightPixel bmat fg]
timed "up"    [u: rcvMatUpPixel bmat fg]
timed "down"  [d: rcvMatDownPixel bmat fg]
border: copy []
timed "border" [rcvMatGetBorder bmat fg border]
timed "trace" [
	visited: matrix/init/value 2 32 size 0
	foreach p border [rcvSetContourValue visited p 255]
	count: length? border
	p: first border
	i: 1
	s: copy ""
	perimeter: 0
	while [i < count] [
		c: rcvMatGetChainCode visited p 255
		rcvSetContourValue visited p 0
		if c >= 0 [append s form c perimeter: perimeter + 1]
		p: rcvGetContours p c
		i: i + 1
	]
]
print ["surface" surface]
print ["left" l/x l/y] print ["right" r/x r/y] print ["up" u/x u/y] print ["down" d/x d/y]
print ["border" count]
; the last line apart: RedCV looks for its south neighbours past the matrix
inner: 0
foreach p border [if p/y < (size/y - 1) [inner: inner + 1]]
print ["inner" inner]
b: 0
foreach p border [if p/y < (size/y - 1) [b: b * 31 + (p/y * size/x + p/x) // 1000003]]
print ["border-hash" b]
print ["perimeter" perimeter]
print ["codes" s]
