Red [
	Title: "What RedCV reads past the end of its matrices"
	Note:  "Compile as reference.red.  edges IMAGE.png BW|WB 0|1"
]
; RedCV's border check and chain code read the line below the last one.  This
; runs RedCV's own unmodified routines twice:
;   raw   on matrices made as the sample makes them, printing the cells that
;         lie past each end, before and after the call;
;   zero  on matrices with two more lines of zeros in memory, whose rows field
;         is then set back to the image's height, so those reads are defined.
#include %redcv/libs/core/rcvCore.red
#include %redcv/libs/matrix/rcvMatrix.red
#include %redcv/libs/imgproc/rcvFreeman.red
#include %redcv/libs/math/rcvStats.red

peek: routine [
	mx [object!] pos [integer!] return: [integer!]
	/local vec [red-vector!] head [byte-ptr!] unit [integer!]
][
	unit: mat/get-unit mx
	vec: mat/get-data mx
	head: vector/rs-head vec
	vector/get-value-int as int-ptr! head + (pos * unit) unit
]
cells: func [name mx from n /local i][
	prin [name ""]
	i: 0
	while [i < n][prin [peek mx from + i ""] i: i + 1]
	print ""
]

args: split trim/with any [system/script/args ""] #"'" " "
fg: to-integer args/3
img1: load to-file args/1
size: img1/size
w: size/x  h: size/y  n: w * h
img2: rcvCreateImage size
either args/2 = "WB" [rcv2WB img1 img2][rcv2BW img1 img2]
m: matrix/init/value 2 32 size 0
rcvImage2Mat img2 m
bmat: rcvMakeBinaryMat m

trace: func [visited border /local p i c s][
	p: first border
	i: 1
	s: copy ""
	while [i < length? border][
		c: rcvMatGetChainCode visited p 255
		rcvSetContourValue visited p 0
		if c >= 0 [append s form c]
		p: rcvGetContours p c
		i: i + 1
	]
	s
]
show-border: func [name border][
	prin [name ""]
	foreach p border [prin [p/y * w + p/x ""]]
	print ""
]

print ["size" w h]
border: copy []
cells "raw-b-tail" bmat n w + 1
rcvMatGetBorder bmat fg border
cells "raw-b-tail-after" bmat n w + 1
show-border "raw-border" border
visited: matrix/init/value 2 32 size 0
foreach p border [rcvSetContourValue visited p 255]
cells "raw-v-tail" visited n w + 1
s: trace visited border
rawv: visited
cells "raw-v-tail-after" visited n w + 1
print ["raw-codes" s]

zmat: matrix/init/value 2 8 as-pair w h + 2 0
i: 1
foreach v bmat/data [zmat/data/:i: v i: i + 1]
zmat/rows: h
border: copy []
cells "zero-b-tail" zmat n w + 1
rcvMatGetBorder zmat fg border
show-border "zero-border" border
visited: matrix/init/value 2 32 as-pair w h + 2 0
visited/rows: h
foreach p border [rcvSetContourValue visited p 255]
s: trace visited border
cells "zero-v-tail-after" visited n w + 1
print ["zero-codes" s]
; last, because a large matrix can start its own page, and then reading before
; it stops the program (RedCV's chain code does read there, from the top line)
cells "raw-v-head" rawv 0 - w - 1 w + 1
