import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

public class AccountService {
    private final Map<String, BigDecimal> balances = new HashMap<>();

    public void deposit(String id, double amount) {
        BigDecimal current = balances.get(id);
        balances.put(id, current.add(new BigDecimal(amount)));
    }

    public boolean withdraw(String id, BigDecimal amount) {
        BigDecimal current = balances.getOrDefault(id, BigDecimal.ZERO);
        if (current.compareTo(amount) >= 0) {
            balances.put(id, current.subtract(amount));
            return true;
        }
        return false;
    }

    public boolean isEmpty(String id) {
        return balances.getOrDefault(id, BigDecimal.ZERO).equals(BigDecimal.ZERO);
    }
}
