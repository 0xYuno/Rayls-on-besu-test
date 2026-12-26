module github.com/raylsnetwork/rayls-sovereign-relayer

go 1.26.4

require github.com/iden3/go-iden3-crypto v0.0.17

require (
	github.com/dchest/blake512 v1.0.0 // indirect
	golang.org/x/crypto v0.17.0 // indirect
	golang.org/x/sys v0.15.0 // indirect
)

replace golang.org/x/crypto => github.com/golang/crypto v0.17.0

replace golang.org/x/sys => github.com/golang/sys v0.15.0
