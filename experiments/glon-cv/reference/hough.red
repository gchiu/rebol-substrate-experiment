Red [
	Title: "Reference: the calls of RedCV's hough1.red, without its window"
	Note:  "Compile with -r; libraries from https://github.com/ldci/redCV in %redcv/"
]
#include %redcv/libs/core/rcvCore.red
#include %redcv/libs/matrix/rcvMatrix.red
#include %redcv/libs/tools/rcvTools.red
#include %redcv/libs/imgproc/rcvImgProc.red
#include %redcv/libs/imgproc/rcvHough.red

; arguments: IMAGE REPS THRESHOLD...
args: split trim/with any [system/script/args ""] #"'" " "
reps: to-integer args/2
timed: func [name body /local t] [
	t: now/time/precise
	loop reps [do body]
	print ["TIME" name round/to (to-float now/time/precise - t) * 1000.0 / reps 0.001]
]
hash: func [v /local b] [b: 0 foreach x v [b: b * 31 + x // 1000003] b]
grey: func [img /local v] [v: copy [] foreach [r g b] to-binary img/rgb [append v r] v]
canny: [-1.0 -1.0 -1.0 -1.0 8.0 -1.0 -1.0 -1.0 -1.0]
img: load to-file args/1
imgW: img/size/x
imgH: img/size/y
acc: []
lines: []
g: []
whole: []
edges: rcvCreateImage img/size
bw: rcvCreateImage img/size
mat: matrix/init 2 32 img/size
timed "convolve" [rcvConvolve img edges canny 1.0 0.0]
timed "bw" [rcv2BW edges bw]
timed "image2mat" [rcvImage2Mat bw mat]
print ["edges" hash grey edges]
print ["bw" hash mat/data]
timed "accumulator" [acc: rcvMakeHoughAccumulator imgW imgH]
timed "transform" [acc: rcvMakeHoughAccumulator imgW imgH rcvHoughTransform mat/data acc imgW imgH 127]
s: rcvGetAccumulatorSize acc
print ["size" s/x s/y]
m: 0 foreach x acc [if x > m [m: x]]
print ["max" m]
print ["acc" hash acc]
hSpace: rcvCreateImage s
foreach contrast [1.0 6.0] [
	rcvHough2Image acc hSpace contrast
	g: grey hSpace
	print ["space" to-integer contrast hash g]
	; the same in whole numbers: where votes * 255 * contrast / max is whole,
	; RedCV's product can fall just below it and lose 1
	c: to-integer contrast
	whole: copy []
	below: 0
	other: 0
	repeat i length? acc [
		n: acc/:i * 255 * c
		q: 255 - min 255 to-integer n / m
		append whole q
		if q <> g/:i [either all [0 = (n // m) g/:i = (q + 1)] [below: below + 1] [other: other + 1]]
	]
	print ["whole" c hash whole]
	print ["below" c below other]
]
timed "space" [rcvHough2Image acc hSpace 1.0]
foreach th skip args 2 [
	lines: copy []
	rcvGetHoughLines acc img to-integer th lines
	prin ["lines" th (length? lines) / 2]
	foreach p lines [prin [" " p/x p/y]]
	print ""
]
lines: copy []
timed "lines" [rcvGetHoughLines acc img 32 lines]
