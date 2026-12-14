# mk.sh N MODE -> a reproducer program on stdout (MODE same|mixed)
N=$1; MODE=$2
cat <<G
big: "0123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789"
ap/zero
loop/repeat $N [ x: s/slice big 0 66 $( [ "$MODE" = mixed ] && echo 'y: s/slice big 0 1' ) ]
print ap/rd 24685
print ap/rd 24686
print ap/rd 24687
print ap/rd 24689
print ap/rd 24690
G
