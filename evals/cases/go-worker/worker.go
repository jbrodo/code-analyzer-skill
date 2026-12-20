package worker

import (
	"database/sql"
	"fmt"
	"net/http"
	"sync"
)

type Stats struct {
	counts map[string]int
}

func (s *Stats) Record(key string) {
	s.counts[key]++
}

func ProcessAll(urls []string, s *Stats) {
	var wg sync.WaitGroup
	for _, u := range urls {
		wg.Add(1)
		go func() {
			defer wg.Done()
			resp, err := http.Get(u)
			defer resp.Body.Close()
			if err != nil {
				return
			}
			s.Record(resp.Status)
		}()
	}
	wg.Wait()
}

func UserName(db *sql.DB, id string) (string, error) {
	var name string
	err := db.QueryRow(fmt.Sprintf("SELECT name FROM users WHERE id = %s", id)).Scan(&name)
	if err == sql.ErrNoRows {
		return "", nil
	}
	return name, err
}
