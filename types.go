// Stand-in for the relayer types package: only the Point struct is needed.
package types

import "math/big"

type Point struct{ X, Y *big.Int }
