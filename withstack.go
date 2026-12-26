// Stand-in for the relayer error wrapper.
package withstack

import "fmt"

func Errorf(f string, a ...any) error { return fmt.Errorf(f, a...) }
func Wrap(err error) error { return err }
