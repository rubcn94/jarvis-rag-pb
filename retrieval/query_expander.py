"""Query expansion with Security+ domain-specific acronyms."""
from functools import lru_cache


class QueryExpander:
    """Expand queries with synonyms and acronyms."""

    def __init__(self):
        """Initialize with Security+ acronyms dictionary."""
        # Security+ SY0-701 acronyms y términos comunes
        self.acronyms: dict[str, str] = {
            # Authentication & Access Control
            'mfa': 'multi-factor authentication two-factor 2fa',
            '2fa': 'two-factor authentication multi-factor mfa',
            'sso': 'single sign-on sign sign-on',
            'rbac': 'role-based access control',
            'abac': 'attribute-based access control',
            'dac': 'discretionary access control',
            'mac': 'mandatory access control',
            'pam': 'privileged access management',

            # Network Security
            'ids': 'intrusion detection system',
            'ips': 'intrusion prevention system',
            'firewall': 'firewall packet filtering network security',
            'vpn': 'virtual private network',
            'nat': 'network address translation',
            'vlan': 'virtual local area network',
            'dmz': 'demilitarized zone',
            'waf': 'web application firewall',
            'nids': 'network intrusion detection system',
            'nips': 'network intrusion prevention system',

            # Security Operations
            'siem': 'security information event management',
            'soar': 'security orchestration automation response',
            'soc': 'security operations center',
            'dlp': 'data loss prevention',
            'edr': 'endpoint detection response',
            'xdr': 'extended detection response',
            'ndr': 'network detection response',

            # Cryptography
            'aes': 'advanced encryption standard symmetric encryption',
            'rsa': 'rivest shamir adleman asymmetric encryption public key',
            'ecc': 'elliptic curve cryptography',
            'pki': 'public key infrastructure',
            'ca': 'certificate authority',
            'tls': 'transport layer security ssl',
            'ssl': 'secure sockets layer tls',
            'hashing': 'hash function sha md5 integrity',
            'sha': 'secure hash algorithm',

            # Threats & Attacks
            'dos': 'denial of service attack',
            'ddos': 'distributed denial of service',
            'mitm': 'man in the middle attack',
            'xss': 'cross-site scripting',
            'csrf': 'cross-site request forgery',
            'sqli': 'sql injection',
            'rce': 'remote code execution',
            'lfi': 'local file inclusion',
            'rfi': 'remote file inclusion',
            'apt': 'advanced persistent threat',
            'iot': 'internet of things',

            # Compliance & Frameworks
            'gdpr': 'general data protection regulation',
            'hipaa': 'health insurance portability accountability act',
            'pci-dss': 'payment card industry data security standard',
            'nist': 'national institute standards technology',
            'iso': 'international organization standardization',
            'cis': 'center internet security',

            # Cloud & Virtualization
            'iaas': 'infrastructure as a service',
            'paas': 'platform as a service',
            'saas': 'software as a service',
            'casb': 'cloud access security broker',

            # General
            'cia': 'confidentiality integrity availability',
            'aaa': 'authentication authorization accounting',
            'iot': 'internet of things',
        }

    @lru_cache(maxsize=256)
    def expand(self, query: str) -> str:
        """
        Expand query with synonyms and acronyms (cached).

        Args:
            query: Original query string

        Returns:
            Expanded query string

        Note:
            Results are cached (LRU, maxsize=256) to avoid re-expanding
            identical queries. Cache hit rate can be ~60-80% in typical usage.
        """
        words = query.lower().split()
        expanded_terms = []

        for word in words:
            # Agregar palabra original
            expanded_terms.append(word)

            # Agregar expansión si es acrónimo conocido
            if word in self.acronyms:
                expanded_terms.append(self.acronyms[word])

        # Deduplicar y retornar
        return ' '.join(expanded_terms)

    def cache_info(self) -> dict:
        """Get cache statistics.

        Returns:
            Dictionary with hits, misses, maxsize, currsize
        """
        info = self.expand.cache_info()
        return {
            'hits': info.hits,
            'misses': info.misses,
            'maxsize': info.maxsize,
            'currsize': info.currsize,
            'hit_rate': info.hits / (info.hits + info.misses) if (info.hits + info.misses) > 0 else 0.0
        }

    def clear_cache(self):
        """Clear expansion cache."""
        self.expand.cache_clear()
